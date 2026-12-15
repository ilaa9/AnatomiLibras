# AnatomiLibras

Plataforma web educacional que integra o ensino de Anatomia Humana à Língua Brasileira de Sinais (LIBRAS),
para dar autonomia a estudantes surdos no ensino superior da área da saúde.

**Estado atual:** Sprint 4 (videoaulas e quizzes), Sprint 5 (painéis e gestão), Sprint 3 (atlas anatômico 3D) e Sprint 2 (glossário em LIBRAS). Veja o [changelog](CHANGELOG.md) e as
release notes de cada sprint: [Sprint 2](docs/release-notes/sprint-2.md) · [Sprint 3](docs/release-notes/sprint-3.md) · [Sprint 4](docs/release-notes/sprint-4.md) · [Sprint 5](docs/release-notes/sprint-5.md). Toda sprint publica suas release notes em `docs/release-notes/`.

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

Para usar a **gestão do glossário** (cadastro de termos, envio de vídeos e validação), defina o token antes de iniciar:

```bash
ANATOMILIBRAS_ADMIN_TOKEN='um-token-longo-e-secreto' python -m backend.app
# depois abra http://127.0.0.1:5000/admin.html
```

Sem o token, as rotas de gestão ficam desativadas. Vídeos e imagens enviados ficam na pasta `uploads/`
(ou em `ANATOMILIBRAS_UPLOADS`). Em produção, sirva o sistema apenas por HTTPS.

Para **contas e painéis** (Sprint 5), crie a instituição e o primeiro administrador no terminal e defina um segredo para as sessões:

```bash
python -m backend.manage instituicao "Nome da instituição"
python -m backend.manage admin --instituicao 1 --nome "Seu nome" --email voce@instituicao.br
ANATOMILIBRAS_SECRET='um-segredo-longo' ANATOMILIBRAS_HTTPS=1 python -m backend.app   # HTTPS=1 só atrás de HTTPS
```

Recuperação de senha: defina `ANATOMILIBRAS_SMTP_HOST`, `ANATOMILIBRAS_SMTP_FROM` e `ANATOMILIBRAS_PUBLIC_URL` (opcionais `_SMTP_PORT`, `_SMTP_USER`, `_SMTP_PASSWORD`) para enviar o link por e-mail; sem isso, o administrador gera o link no painel ou você roda `python -m backend.manage senha --email pessoa@instituicao.br`.

`python -m backend.manage demo` cria dados **fictícios** para testar os painéis localmente (nunca use em produção).

Para gerar a versão estática (GitHub Pages): `python scripts/build_static.py` (saída em `site/`; publicada na branch `gh-pages`).

O banco SQLite (`anatomilibras.db`) é criado e populado na primeira execução. Para outro caminho,
defina `ANATOMILIBRAS_DB`.

Documentação: `docs/arquitetura.md`, `docs/modelo-de-dados.md`, `docs/identidade-visual.md` e `docs/release-notes/`. Auditoria de contraste: `node scripts/auditar_contraste.mjs URL`.

Fontes Nunito e Fredoka: SIL Open Font License 1.1 (`backend/static/fonts/`).

## Estrutura

```
backend/
  app.py            API REST (Flask) e servidor dos arquivos estáticos
  contas.py         contas, perfis, painéis, gestão institucional e feedback (Sprint 5)
  aulas.py          videoaulas, quizzes, progresso, gestão de conteúdo e análise para o professor (Sprint 4)
  aulas_data.py     6 videoaulas e 36 perguntas de partida (conteúdo a revisar por professor de Anatomia)
  manage.py         comandos do operador: instituição, administrador, dados de demonstração
  demo.py           dados FICTÍCIOS de demonstração
  glossary.py       glossário em LIBRAS: consulta pública, gestão, uploads, validação e histórico
  db.py             esquema SQLite, cadastro de modelos com licença obrigatória, carga inicial
  atlas_data.py     sistemas, termos e estruturas (modelos esquemáticos, CC0-1.0)
  static/           interface (HTML, CSS e JavaScript puro)
    js/viewer.js    visualizador 3D em Canvas 2D (sem dependências)
    js/atlas.js     interface do atlas: sistemas, lista, painel e créditos
    js/common.js    funções comuns e player de vídeo (velocidade e repetição)
    glossario.html + js/glossario.js   busca, filtros e página do termo
    admin.html + js/admin.js           gestão do glossário
scripts/
  build_static.py   gera a versão estática para o GitHub Pages
tests/
  test_api.py       testes de API e dados (pytest)
  test_glossary.py  testes do glossário e da gestão (pytest)
  test_contas.py    testes de contas, permissões, painéis e feedback (pytest)
  e2e_paineis.mjs   testes dos painéis no navegador
  e2e.mjs           testes do atlas no navegador (Playwright + Chrome)
  e2e_glossario.mjs testes do glossário e da gestão no navegador
docs/release-notes/ release notes de cada sprint
```

## Controles do atlas 3D

Mouse ou toque: arrastar gira; roda ou pinça dá zoom; clique ou toque seleciona.
Teclado (com o modelo em foco): setas giram, Shift + setas movem, + e − dão zoom, 0 restaura a vista.
