# OrgEduc - Gestão de Redes

Sistema web de documentação as-built de rede estruturada, feito para a EEEP Rita Aguiar Barbosa.
Registra a cadeia completa: ponto de rede > patch panel/porta > porta do switch > categoria do cabo.

Equipe: Francisco William, Francisco Italo, Carlos Eduardo Saboia e Witalo.

## Funcionalidades
- Cadastro de setores, patch panels, switches e categorias de cabo
- Cadastro de pontos de rede e das máquinas (notebooks e PCs)
- Gerador de etiquetas de identificação
- Testes de certificação com validação automática PASS/FAIL
- Diagrama de topologia gerado automaticamente a partir do banco
- Consulta ao banco de dados e exportação do script SQL

## Tecnologias
Python, Flask e SQLite.

## Como rodar
    py -m pip install flask
    py app.py

Abra http://127.0.0.1:5000

## Banco de dados
O script PostgreSQL fica no repositório orgeduc-banco.
