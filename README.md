# AnatomiLibras

Plataforma web educacional que integra o ensino de Anatomia Humana à Língua Brasileira de Sinais (LIBRAS),
para dar autonomia a estudantes surdos no ensino superior da área da saúde.

**Estado atual:** Sprint 3 (atlas anatômico 3D). Veja o [changelog](CHANGELOG.md) e as
[release notes](docs/release-notes/sprint-3.md). Toda sprint publica suas release notes em `docs/release-notes/`.

**Demonstração online:** https://ilaa9.github.io/AnatomiLibras/ (versão estática, somente leitura).

## Princípios

- Acessibilidade desde a arquitetura (WCAG 2.2 AA como meta).
- Nenhum sinal de LIBRAS é inventado ou traduzido automaticamente: só há vídeo depois de cadastro e validação.
- Nenhum modelo 3D entra sem autor, fonte e licença registrados.

## Executar

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m backend.app        # http://127.0.0.1:5000
python -m pytest             # testes de API e dados
```

Para gerar a versão estática (GitHub Pages): `python scripts/build_static.py` (saída em `site/`; publicada na branch `gh-pages`).

O banco SQLite (`anatomilibras.db`) é criado e populado na primeira execução. Para outro caminho,
defina `ANATOMILIBRAS_DB`.

## Estrutura

```
backend/
  app.py            API REST (Flask) e servidor dos arquivos estáticos
  db.py             esquema SQLite, cadastro de modelos com licença obrigatória, carga inicial
  atlas_data.py     sistemas, termos e estruturas (modelos esquemáticos, CC0-1.0)
  static/           interface (HTML, CSS e JavaScript puro)
    js/viewer.js    visualizador 3D em Canvas 2D (sem dependências)
    js/atlas.js     interface do atlas: sistemas, lista, painel e créditos
scripts/
  build_static.py   gera a versão estática para o GitHub Pages
tests/
  test_api.py       testes de API e dados (pytest)
  e2e.mjs           testes no navegador (Playwright + Chrome)
docs/release-notes/ release notes de cada sprint
```

## Controles do atlas 3D

Mouse ou toque: arrastar gira; roda ou pinça dá zoom; clique ou toque seleciona.
Teclado (com o modelo em foco): setas giram, Shift + setas movem, + e − dão zoom, 0 restaura a vista.
