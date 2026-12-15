# Changelog

Cada sprint tem release notes completas em `docs/release-notes/`.

## v0.8.4
- Quizzes de sinal, termo e 3D: perguntas que correlacionam a animação 3D do avatar com os modelos 3D do atlas (avatar→termo, avatar→modelo, modelo→avatar). Movimento de demonstração, não é sinal em LIBRAS.

## v0.8.0 — Sprint 4 (videoaulas e quizzes)
- Videoaulas com capítulos, legendas, transcrição, velocidade e janela de LIBRAS (só preenchida com gravação enviada; validação só pelo administrador); quizzes corrigidos no servidor, com perguntas de sinal, termo, imagem e modelo 3D, pergunta em LIBRAS, sinal do termo na correção e pergunta de reconhecer o sinal com explicações e link para o glossário; gestão de aulas e quizzes por professores; progresso e desempenho nos painéis. Ver `docs/release-notes/sprint-4.md`.

## v0.7.0 — Sprint 1 (estrutura, autenticação e identidade visual)
- Fontes arredondadas e cores vivas por sistema; página inicial, rodapé e privacidade; atlas em `atlas.html`; recuperação de senha, edição de perfil e exportação de dados. Ver `docs/release-notes/sprint-1.md`.

## v0.6.0 — Sprint 5 (painéis e gestão institucional)
- Painéis do estudante, do professor e do administrador; contas, turmas, indicadores, feedback e suporte; dados fictícios de demonstração online. Ver `docs/release-notes/sprint-5.md`.

## v0.5.0 — Animação 3D de demonstração
- Avatar 3D (Canvas 2D) com animação por quadros-chave na página do termo; não é sinal em LIBRAS. Ver `docs/release-notes/sprint-3-1-v0.5.0.md`.

## v0.4.1 — Sprint 2 (glossário com mídia de demonstração)
- Vídeo e imagem de demonstração para os 28 termos; nova situação `demonstracao` (não é sinal em LIBRAS). Ver `docs/release-notes/sprint-2-v0.4.1.md`.

## v0.4.0-sprint2 — 2026-12-13

Glossário anatômico em LIBRAS. Detalhes em [docs/release-notes/sprint-2.md](docs/release-notes/sprint-2.md).

- Glossário com busca (sem acento, por prefixo) e filtro por sistema; página do termo com o sinal em destaque.
- Selos de situação do sinal (sem vídeo, provisório, validado) com quem validou e o perfil do validador.
- Variações regionais do sinal, cada uma com vídeo e validação próprios.
- Gestão: criar e editar termos, enviar vídeos MP4 e imagens com texto alternativo, histórico de alterações (protegida por token).
- Player com velocidade (0,5×, 0,75×, 1×) e repetição; ligação entre atlas 3D e glossário nos dois sentidos.
- 23 novos testes de API e 45 verificações no navegador; demonstração estática atualizada.

## v0.3.0-sprint3 — 2026-12-01

Atlas anatômico 3D interativo. Detalhes em [docs/release-notes/sprint-3.md](docs/release-notes/sprint-3.md).

- Visualizador 3D em Canvas 2D com rotação, zoom, deslocamento, seleção e camadas.
- 3 sistemas com modelo esquemático (esquelético, muscular, cardiovascular) e 5 com aviso de "sem modelo".
- Painel com nome, descrição, termo do glossário e situação do sinal em LIBRAS.
- Lista de estruturas pesquisável como alternativa ao modelo 3D.
- Registro obrigatório de autor, fonte e licença por modelo; créditos na página.
- Demonstração online estática no GitHub Pages (`scripts/build_static.py`).
- API REST do atlas, 21 testes de API e 31 verificações no navegador.
