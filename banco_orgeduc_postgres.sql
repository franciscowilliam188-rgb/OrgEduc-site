-- ==========================================================
-- BANCO DE DADOS: OrgEduc - Gestão de Redes (as-built)
-- Cadeia: ponto de rede -> patch panel/porta -> porta do
--         switch -> categoria do cabo -> testes de certificação
-- SGBD: PostgreSQL (compatível com o SQL Editor do Supabase)
-- ==========================================================

-- =========================
-- TABELA: setor
-- =========================
CREATE TABLE setor (
    id_setor SERIAL PRIMARY KEY,
    nome VARCHAR(100) NOT NULL UNIQUE
);

-- =========================
-- TABELA: categoria_cabo
-- =========================
CREATE TABLE categoria_cabo (
    id_categoria_cabo SERIAL PRIMARY KEY,
    nome VARCHAR(20) NOT NULL UNIQUE
);

-- =========================
-- TABELA: patch_panel
-- =========================
CREATE TABLE patch_panel (
    id_patch_panel SERIAL PRIMARY KEY,
    nome VARCHAR(20) NOT NULL UNIQUE,
    rack VARCHAR(30),
    qtd_portas INT NOT NULL CHECK (qtd_portas > 0)
);

-- =========================
-- TABELA: switch_rede
-- =========================
CREATE TABLE switch_rede (
    id_switch SERIAL PRIMARY KEY,
    nome VARCHAR(20) NOT NULL UNIQUE,
    modelo VARCHAR(50),
    rack VARCHAR(30),
    qtd_portas INT NOT NULL CHECK (qtd_portas > 0)
);

-- =========================
-- TABELA: ponto_rede
-- =========================
CREATE TABLE ponto_rede (
    id_ponto_rede SERIAL PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    localizacao VARCHAR(100),
    id_setor INT NOT NULL,

    FOREIGN KEY (id_setor)
        REFERENCES setor(id_setor)
);

-- =========================
-- TABELA: maquina
-- (notebook, PC novo ou PC reaproveitado;
--  o ponto de rede é opcional)
-- =========================
CREATE TABLE maquina (
    id_maquina SERIAL PRIMARY KEY,
    nome VARCHAR(50) NOT NULL UNIQUE,
    tipo VARCHAR(20) NOT NULL
        CHECK (tipo IN ('Notebook', 'PC novo', 'PC reaproveitado')),
    patrimonio VARCHAR(30),
    observacao VARCHAR(200),
    id_setor INT NOT NULL,
    id_ponto_rede INT UNIQUE,

    FOREIGN KEY (id_setor)
        REFERENCES setor(id_setor),

    FOREIGN KEY (id_ponto_rede)
        REFERENCES ponto_rede(id_ponto_rede)
        ON DELETE SET NULL
);

-- =========================
-- TABELA: enlace
-- (liga o ponto ao patch panel/porta, à porta do
--  switch e à categoria do cabo; 1 ponto = 1 enlace)
-- =========================
CREATE TABLE enlace (
    id_enlace SERIAL PRIMARY KEY,
    id_ponto_rede INT NOT NULL UNIQUE,
    id_patch_panel INT NOT NULL,
    porta_patch_panel INT NOT NULL CHECK (porta_patch_panel > 0),
    id_switch INT NOT NULL,
    porta_switch INT NOT NULL CHECK (porta_switch > 0),
    id_categoria_cabo INT NOT NULL,
    comprimento_m DECIMAL(6,1),

    UNIQUE (id_patch_panel, porta_patch_panel),
    UNIQUE (id_switch, porta_switch),

    FOREIGN KEY (id_ponto_rede)
        REFERENCES ponto_rede(id_ponto_rede)
        ON DELETE CASCADE,

    FOREIGN KEY (id_patch_panel)
        REFERENCES patch_panel(id_patch_panel),

    FOREIGN KEY (id_switch)
        REFERENCES switch_rede(id_switch),

    FOREIGN KEY (id_categoria_cabo)
        REFERENCES categoria_cabo(id_categoria_cabo)
);

-- =========================
-- TABELA: limite_norma
-- (limites usados na validação PASS/FAIL)
-- =========================
CREATE TABLE limite_norma (
    id_limite SERIAL PRIMARY KEY,
    id_categoria_cabo INT NOT NULL,
    parametro VARCHAR(50) NOT NULL,
    tipo VARCHAR(3) NOT NULL CHECK (tipo IN ('max', 'min')),
    limite DECIMAL(8,2) NOT NULL,
    unidade VARCHAR(10),

    UNIQUE (id_categoria_cabo, parametro),

    FOREIGN KEY (id_categoria_cabo)
        REFERENCES categoria_cabo(id_categoria_cabo)
);

-- =========================
-- TABELA: teste_certificacao
-- =========================
CREATE TABLE teste_certificacao (
    id_teste SERIAL PRIMARY KEY,
    id_enlace INT NOT NULL,
    parametro VARCHAR(50) NOT NULL,
    valor_medido DECIMAL(8,2) NOT NULL,
    limite_aplicado DECIMAL(8,2) NOT NULL,
    resultado VARCHAR(4) NOT NULL CHECK (resultado IN ('PASS', 'FAIL')),
    data_teste TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tecnico VARCHAR(50),

    FOREIGN KEY (id_enlace)
        REFERENCES enlace(id_enlace)
        ON DELETE CASCADE
);

-- =========================
-- VISÃO: vw_inventario
-- (cadeia completa de cada ponto de rede)
-- =========================
CREATE VIEW vw_inventario AS
SELECT
    p.codigo AS ponto_rede,
    s.nome AS setor,
    pp.nome || '-P' || LPAD(e.porta_patch_panel::TEXT, 2, '0') AS patch_panel_porta,
    sw.nome || '-P' || LPAD(e.porta_switch::TEXT, 2, '0') AS switch_porta,
    c.nome AS categoria_cabo,
    e.comprimento_m
FROM enlace e
JOIN ponto_rede p ON p.id_ponto_rede = e.id_ponto_rede
JOIN setor s ON s.id_setor = p.id_setor
JOIN patch_panel pp ON pp.id_patch_panel = e.id_patch_panel
JOIN switch_rede sw ON sw.id_switch = e.id_switch
JOIN categoria_cabo c ON c.id_categoria_cabo = e.id_categoria_cabo;
