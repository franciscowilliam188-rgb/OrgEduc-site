"""OrgEduc - Gestão de Redes (documentação as-built).
Rodar:  pip install flask  ->  python app.py  ->  http://127.0.0.1:5000
"""
import os, sqlite3
from datetime import datetime
from flask import Flask, g, request, redirect, url_for, render_template, render_template_string, Response
from jinja2 import DictLoader

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "orgeduc.db")
app = Flask(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS setores(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS categorias_cabo(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS patch_panels(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL, rack TEXT, qtd_portas INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS switches(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL, modelo TEXT, rack TEXT, qtd_portas INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pontos_rede(id INTEGER PRIMARY KEY, codigo TEXT UNIQUE NOT NULL,
  setor_id INTEGER NOT NULL REFERENCES setores(id), localizacao TEXT);
CREATE TABLE IF NOT EXISTS maquinas(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL,
  tipo TEXT NOT NULL CHECK(tipo IN ('Notebook','PC novo','PC reaproveitado')),
  setor_id INTEGER NOT NULL REFERENCES setores(id),
  ponto_id INTEGER UNIQUE REFERENCES pontos_rede(id) ON DELETE SET NULL,
  patrimonio TEXT, observacao TEXT);
CREATE TABLE IF NOT EXISTS enlaces(id INTEGER PRIMARY KEY,
  ponto_id INTEGER UNIQUE NOT NULL REFERENCES pontos_rede(id),
  pp_id INTEGER NOT NULL REFERENCES patch_panels(id), pp_porta INTEGER NOT NULL,
  sw_id INTEGER NOT NULL REFERENCES switches(id), sw_porta INTEGER NOT NULL,
  categoria_id INTEGER NOT NULL REFERENCES categorias_cabo(id), comprimento_m REAL,
  UNIQUE(pp_id, pp_porta), UNIQUE(sw_id, sw_porta));
CREATE TABLE IF NOT EXISTS limites_norma(id INTEGER PRIMARY KEY,
  categoria_id INTEGER NOT NULL REFERENCES categorias_cabo(id), parametro TEXT NOT NULL,
  tipo TEXT NOT NULL CHECK(tipo IN ('max','min')), limite REAL NOT NULL, unidade TEXT,
  UNIQUE(categoria_id, parametro));
CREATE TABLE IF NOT EXISTS testes(id INTEGER PRIMARY KEY, enlace_id INTEGER NOT NULL REFERENCES enlaces(id),
  parametro TEXT NOT NULL, valor REAL NOT NULL, limite REAL NOT NULL, resultado TEXT NOT NULL,
  data TEXT NOT NULL, tecnico TEXT);
"""

def seed(db):
    """Comeca vazio: so as categorias de cabo. Os limites da norma sao cadastrados em /limites."""
    db.executemany("INSERT INTO categorias_cabo(nome) VALUES(?)", [("Cat5e",), ("Cat6",), ("Cat6A",)])
    db.commit()

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    db = sqlite3.connect(DB)
    db.executescript(SCHEMA)
    if not db.execute("SELECT 1 FROM categorias_cabo").fetchone():
        seed(db)
    db.close()

def q(sql, args=()):
    return get_db().execute(sql, args).fetchall()

ENLACE_SQL = """
SELECT e.*, p.codigo ponto, s.nome setor, pp.nome pp, sw.nome sw, c.nome cat,
 pp.nome||'-P'||printf('%02d',e.pp_porta) cod_pp,
 sw.nome||'-P'||printf('%02d',e.sw_porta) cod_sw,
 (SELECT COUNT(*) FROM testes t WHERE t.enlace_id=e.id) n_testes,
 (SELECT COUNT(*) FROM testes t WHERE t.enlace_id=e.id AND t.resultado='FAIL'
    AND t.id=(SELECT MAX(id) FROM testes WHERE enlace_id=t.enlace_id AND parametro=t.parametro)) n_fail
FROM enlaces e JOIN pontos_rede p ON p.id=e.ponto_id JOIN setores s ON s.id=p.setor_id
JOIN patch_panels pp ON pp.id=e.pp_id JOIN switches sw ON sw.id=e.sw_id
JOIN categorias_cabo c ON c.id=e.categoria_id ORDER BY sw.nome, e.sw_porta"""

def enlaces():
    out = []
    for r in q(ENLACE_SQL):
        d = dict(r)
        d["status"] = "SEM TESTE" if not d["n_testes"] else ("FAIL" if d["n_fail"] else "PASS")
        out.append(d)
    return out

# ---------- Topologia (SVG gerado do banco) ----------
def topologia_svg(lista):
    cor = {"PASS": "#2e7d5b", "FAIL": "#b4423f", "SEM TESTE": "#9aa5b1"}
    h = 70 + len(lista) * 56
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {h}" font-family="Segoe UI,Arial" font-size="13">']
    for x, t in [(20, "Switch"), (330, "Patch panel"), (650, "Ponto de rede")]:
        s.append(f'<text x="{x}" y="28" font-weight="700" fill="#1d3a5f">{t}</text>')
    for i, e in enumerate(lista):
        y = 50 + i * 56
        c = cor[e["status"]]
        s.append(f'<line x1="200" y1="{y+22}" x2="330" y2="{y+22}" stroke="{c}" stroke-width="3"/>')
        s.append(f'<line x1="530" y1="{y+22}" x2="650" y2="{y+22}" stroke="{c}" stroke-width="3"/>')
        s.append(f'<text x="540" y="{y+14}" fill="#6b7683" font-size="11">{e["cat"]} · {e["comprimento_m"] or "?"} m</text>')
        for x, w, t, sub in [(20, 180, e["cod_sw"], e["sw"]), (330, 200, e["cod_pp"], e["pp"]), (650, 230, e["ponto"], e["setor"])]:
            s.append(f'<rect x="{x}" y="{y}" width="{w}" height="44" rx="6" fill="#fff" stroke="{c}" stroke-width="2"/>')
            s.append(f'<text x="{x+10}" y="{y+19}" font-weight="700" fill="#1d3a5f">{t}</text>')
            s.append(f'<text x="{x+10}" y="{y+36}" fill="#6b7683" font-size="11">{sub}</text>')
        s.append(f'<text x="{650+230-8}" y="{y+19}" text-anchor="end" font-size="11" font-weight="700" fill="{c}">{e["status"]}</text>')
    s.append("</svg>")
    return "".join(s)

# ---------- Rotas ----------
@app.route("/")
def inicio():
    l = enlaces()
    cont = {k: sum(1 for e in l if e["status"] == k) for k in ("PASS", "FAIL", "SEM TESTE")}
    busca = request.args.get("busca", "").strip().upper()
    achados = [e for e in l if busca and busca in (e["ponto"] + e["cod_pp"] + e["cod_sw"]).upper()]
    return render_template("inicio.html", maq=q("SELECT COUNT(*) FROM maquinas")[0][0], total=len(l), cont=cont, busca=busca, achados=achados, pg="inicio")

@app.route("/inventario", methods=["GET", "POST"])
def inventario():
    erro = None
    db = get_db()
    if request.method == "POST":
        f = request.form
        try:
            cur = db.execute("INSERT INTO pontos_rede(codigo,setor_id,localizacao) VALUES(?,?,?)",
                             (f["codigo"].strip().upper(), f["setor_id"], f["localizacao"]))
            db.execute("INSERT INTO enlaces(ponto_id,pp_id,pp_porta,sw_id,sw_porta,categoria_id,comprimento_m) VALUES(?,?,?,?,?,?,?)",
                       (cur.lastrowid, f["pp_id"], f["pp_porta"], f["sw_id"], f["sw_porta"], f["categoria_id"], f["comprimento_m"] or None))
            db.commit()
            return redirect(url_for("inventario"))
        except sqlite3.IntegrityError:
            db.rollback()
            erro = "Código de ponto, porta do patch panel ou porta do switch já está em uso."
    return render_template("inventario.html", lista=enlaces(), erro=erro, pg="inventario",
                           setores=q("SELECT * FROM setores"), pps=q("SELECT * FROM patch_panels"),
                           sws=q("SELECT * FROM switches"), cats=q("SELECT * FROM categorias_cabo"))

@app.route("/cadastros", methods=["GET", "POST"])
def cadastros():
    db, erro = get_db(), None
    if request.method == "POST":
        f = request.form
        try:
            a = f["acao"]
            if a == "setor": db.execute("INSERT INTO setores(nome) VALUES(?)", (f["nome"].strip(),))
            elif a == "pp": db.execute("INSERT INTO patch_panels(nome,rack,qtd_portas) VALUES(?,?,?)", (f["nome"].strip().upper(), f["rack"], f["qtd_portas"]))
            elif a == "sw": db.execute("INSERT INTO switches(nome,modelo,rack,qtd_portas) VALUES(?,?,?,?)", (f["nome"].strip().upper(), f["modelo"], f["rack"], f["qtd_portas"]))
            elif a == "cat": db.execute("INSERT INTO categorias_cabo(nome) VALUES(?)", (f["nome"].strip(),))
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            erro = "Já existe um item com esse nome."
    return render_template("cadastros.html", pg="cadastros", erro=erro, setores=q("SELECT * FROM setores"),
        pps=q("SELECT * FROM patch_panels"), sws=q("SELECT * FROM switches"), cats=q("SELECT * FROM categorias_cabo"))

@app.route("/maquinas", methods=["GET", "POST"])
def maquinas():
    db, erro = get_db(), None
    if request.method == "POST":
        f = request.form
        try:
            db.execute("INSERT INTO maquinas(nome,tipo,setor_id,ponto_id,patrimonio,observacao) VALUES(?,?,?,?,?,?)",
                       (f["nome"].strip().upper(), f["tipo"], f["setor_id"], f["ponto_id"] or None, f["patrimonio"], f["observacao"]))
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            erro = "Já existe uma máquina com esse nome, ou esse ponto de rede já está em uso por outra máquina."
    lista = q("""SELECT m.*, s.nome setor, p.codigo ponto FROM maquinas m JOIN setores s ON s.id=m.setor_id
                 LEFT JOIN pontos_rede p ON p.id=m.ponto_id ORDER BY m.nome""")
    totais = {t: sum(1 for m in lista if m["tipo"] == t) for t in ("Notebook", "PC novo", "PC reaproveitado")}
    return render_template("maquinas.html", pg="maquinas", erro=erro, lista=lista, totais=totais,
        setores=q("SELECT * FROM setores"),
        livres=q("SELECT id,codigo FROM pontos_rede WHERE id NOT IN (SELECT ponto_id FROM maquinas WHERE ponto_id IS NOT NULL) ORDER BY codigo"))

@app.route("/excluir/<tabela>/<int:i>", methods=["POST"])
def excluir(tabela, i):
    db = get_db()
    volta = {"pontos_rede": "inventario", "maquinas": "maquinas"}.get(tabela, "cadastros")
    if tabela not in ("pontos_rede", "maquinas", "setores", "patch_panels", "switches", "categorias_cabo"):
        return redirect(url_for("inicio"))
    try:
        if tabela == "pontos_rede":
            db.execute("DELETE FROM testes WHERE enlace_id IN (SELECT id FROM enlaces WHERE ponto_id=?)", (i,))
            db.execute("DELETE FROM enlaces WHERE ponto_id=?", (i,))
        db.execute(f"DELETE FROM {tabela} WHERE id=?", (i,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return redirect(url_for(volta, erro="Não dá para excluir: esse item está sendo usado por outros cadastros (pontos, máquinas ou enlaces). Exclua eles primeiro."))
    return redirect(url_for(volta))

@app.route("/etiquetas")
def etiquetas():
    return render_template("etiquetas.html", lista=enlaces(), pg="etiquetas")

@app.route("/testes", methods=["GET", "POST"])
def testes():
    db = get_db()
    msg = None
    if request.method == "POST":
        f = request.form
        enl = db.execute("SELECT categoria_id FROM enlaces WHERE id=?", (f["enlace_id"],)).fetchone()
        lim = db.execute("SELECT * FROM limites_norma WHERE categoria_id=? AND parametro=?", (enl["categoria_id"], f["parametro"])).fetchone()
        valor = float(f["valor"].replace(",", "."))
        if lim is None:
            return redirect(url_for("testes", erro="Não há limite cadastrado para esse parâmetro nessa categoria de cabo. Veja Limites da norma."))
        ok = valor <= lim["limite"] if lim["tipo"] == "max" else valor >= lim["limite"]
        db.execute("INSERT INTO testes(enlace_id,parametro,valor,limite,resultado,data,tecnico) VALUES(?,?,?,?,?,?,?)",
                   (f["enlace_id"], f["parametro"], valor, lim["limite"], "PASS" if ok else "FAIL",
                    datetime.now().strftime("%d/%m/%Y %H:%M"), f["tecnico"]))
        db.commit()
        msg = ("PASS" if ok else "FAIL", f"{f['parametro']}: medido {valor} {lim['unidade']} (limite {lim['tipo']} {lim['limite']})")
    hist = q("""SELECT t.*, p.codigo ponto FROM testes t JOIN enlaces e ON e.id=t.enlace_id
                JOIN pontos_rede p ON p.id=e.ponto_id ORDER BY t.id DESC""")
    return render_template("testes.html", hist=hist, msg=msg, pg="testes", lista=enlaces(),
                           params=q("SELECT DISTINCT parametro FROM limites_norma"))

@app.route("/limites", methods=["GET", "POST"])
def limites():
    db, erro = get_db(), None
    if request.method == "POST":
        f = request.form
        try:
            acao = f["acao"]
            if acao == "salvar":
                db.execute("UPDATE limites_norma SET limite=? WHERE id=?", (float(f["limite"].replace(",", ".")), f["id"]))
            elif acao == "novo":
                db.execute("INSERT INTO limites_norma(categoria_id,parametro,tipo,limite,unidade) VALUES(?,?,?,?,?)",
                           (f["categoria_id"], f["parametro"].strip(), f["tipo"], float(f["limite"].replace(",", ".")), f["unidade"].strip()))
            elif acao == "excluir":
                db.execute("DELETE FROM limites_norma WHERE id=?", (f["id"],))
            db.commit()
        except (sqlite3.IntegrityError, ValueError):
            db.rollback()
            erro = "Não foi possível salvar. Confira se o valor é um número e se esse parâmetro já não existe nessa categoria."
    return render_template("limites.html", pg="limites", erro=erro, cats=q("SELECT * FROM categorias_cabo"),
        lim=q("""SELECT l.*, c.nome cat FROM limites_norma l JOIN categorias_cabo c ON c.id=l.categoria_id ORDER BY c.nome, l.parametro"""))

# ---------- Área do banco de dados ----------
TABELAS = ["setores", "categorias_cabo", "patch_panels", "switches", "pontos_rede", "maquinas", "enlaces", "limites_norma", "testes"]

def dump_sql():
    db = get_db()
    out = ["-- OrgEduc - banco de dados (as-built)", "PRAGMA foreign_keys=ON;", "", "-- ESTRUTURA"]
    for t in TABELAS:
        out.append(db.execute("SELECT sql FROM sqlite_master WHERE name=?", (t,)).fetchone()[0] + ";")
    out += ["", "-- DADOS"]
    for t in TABELAS:
        cols = [r[1] for r in db.execute(f"PRAGMA table_info({t})")]
        for row in db.execute(f"SELECT * FROM {t}"):
            v = ",".join("NULL" if x is None else (str(x) if isinstance(x, (int, float)) else "'" + str(x).replace("'", "''") + "'") for x in row)
            out.append(f"INSERT INTO {t}({','.join(cols)}) VALUES({v});")
    return "\n".join(out) + "\n"

@app.route("/banco")
def banco():
    db = get_db()
    t = request.args.get("t", TABELAS[0])
    if t not in TABELAS:
        t = TABELAS[0]
    resumo = [(n, db.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0]) for n in TABELAS]
    cols = db.execute(f"PRAGMA table_info({t})").fetchall()
    fks = {r["from"]: f'{r["table"]}.{r["to"]}' for r in db.execute(f"PRAGMA foreign_key_list({t})")}
    cur = db.execute(f"SELECT * FROM {t} LIMIT 500")
    rows = cur.fetchall()
    return render_template("banco.html", pg="banco", resumo=resumo, t=t, cols=cols, fks=fks, rows=rows)

@app.route("/banco/exportar.sql")
def banco_exportar():
    return Response(dump_sql(), mimetype="text/plain",
                    headers={"Content-Disposition": "attachment; filename=banco_orgeduc.sql"})

@app.route("/topologia")
def topologia():
    l = enlaces()
    return render_template("topologia.html", svg=topologia_svg(l) if l else "", pg="topologia")

init_db()

if __name__ == "__main__":
    app.run(debug=True)
