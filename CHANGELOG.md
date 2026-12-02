# Changelog

Cada sprint tem release notes completas em `docs/release-notes/`.

## v0.3.0-sprint3 — 2026-12-01

Atlas anatômico 3D interativo. Detalhes em [docs/release-notes/sprint-3.md](docs/release-notes/sprint-3.md).

- Visualizador 3D em Canvas 2D com rotação, zoom, deslocamento, seleção e camadas.
- 3 sistemas com modelo esquemático (esquelético, muscular, cardiovascular) e 5 com aviso de "sem modelo".
- Painel com nome, descrição, termo do glossário e situação do sinal em LIBRAS.
- Lista de estruturas pesquisável como alternativa ao modelo 3D.
- Registro obrigatório de autor, fonte e licença por modelo; créditos na página.
- Demonstração online estática no GitHub Pages (`scripts/build_static.py`).
- API REST do atlas, 21 testes de API e 31 verificações no navegador.
