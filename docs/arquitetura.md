# Arquitetura do AnatomiLibras (Sprint 1)

## Visão geral

```
Navegador (HTML + CSS + JavaScript ES modules, sem framework)
   │  fetch JSON (cookie de sessão assinado, cabeçalho X-Requested-With)
   ▼
Flask 3 (backend/app.py + blueprints contas.py e glossary.py)
   │  SQL parametrizado
   ▼
SQLite (anatomilibras.db) + pasta uploads/ (vídeos e imagens do glossário)
```

A versão publicada no GitHub Pages é **estática**: `scripts/build_static.py` exporta a API como arquivos JSON e o JavaScript acrescenta `.json` às chamadas. Nela não há login real; os painéis mostram dados **fictícios** de demonstração.

## Decisão sobre a pilha (desvio do backlog)

O backlog sugeria React + Node + PostgreSQL. O ambiente de desenvolvimento não tinha acesso à rede para instalar pacotes, então foi usado **Python + Flask + SQLite**, JavaScript puro e renderização 3D própria em Canvas 2D. Consequências:

- Vantagens: poucas dependências (Flask), fácil de auditar, funciona offline, demonstração estática idêntica à interface real.
- Limites: SQLite atende a um piloto, não a muitas instituições simultâneas; o atlas 3D usa modelos esquemáticos, não malhas WebGL.
- **Pendente de decisão do responsável pelo produto:** manter essa pilha no MVP ou migrar para PostgreSQL (o SQL usado é simples e portável) e WebGL com modelos de licença verificada.

## Camadas e arquivos

| Camada | Arquivos |
|---|---|
| Rotas e segurança | `backend/app.py` (cabeçalhos CSP, páginas), `backend/contas.py` (contas, painéis, recuperação, LGPD) |
| Glossário | `backend/glossary.py` |
| Dados | `backend/db.py` (esquema e migração), `backend/demo.py` (dados fictícios) |
| Operação | `backend/manage.py` (instituição, administrador, `senha`, `demo`) |
| Interface | `backend/static/*.html`, `css/style.css`, `js/*.js`, `fonts/`, `img/` |
| Publicação estática | `scripts/sync_layout.py` (cabeçalho/rodapé únicos), `scripts/build_static.py` |

## Segurança e privacidade

- Senhas com scrypt e sal; nunca registradas nem devolvidas pela API.
- Sessão em cookie assinado (`HttpOnly`, `SameSite=Lax`, `Secure` com `ANATOMILIBRAS_HTTPS=1`).
- Proteção CSRF: rotas que alteram dados exigem `X-Requested-With: anatomilibras` e `Origin` coerente.
- Limite de tentativas: login, recuperação de senha e feedback (5 por 10 minutos).
- CSP restritiva: sem scripts nem estilos inline; fontes, imagens e mídia só da própria origem.
- Perfis: estudante, professor (só suas turmas) e administrador (só sua instituição).
- Recuperação de senha: resposta idêntica exista ou não o e-mail; token de uso único, validade de 24 h, só o hash é guardado. Com SMTP configurado (`ANATOMILIBRAS_SMTP_HOST`, `_SMTP_FROM`, `_PUBLIC_URL`; opcionais `_SMTP_PORT`, `_SMTP_USER`, `_SMTP_PASSWORD`) o link vai por e-mail; sem SMTP, o administrador da instituição gera o link e o entrega à pessoa. Pelo terminal: `python -m backend.manage senha --email ...`.
- LGPD: consentimento no cadastro, exportação dos próprios dados (`GET /api/conta/meus-dados`), exclusão da conta com remoção dos registros de uso. O aviso (`privacidade.html`) deixa **pendentes** controlador, encarregado (DPO) e prazo de retenção, que dependem da instituição.

## Navegação

Início (`index.html`) · Atlas 3D (`atlas.html`) · Glossário (`glossario.html`) · Suporte (`suporte.html`) · Entrar / Meu painel (`entrar.html`, `painel.html`) · Privacidade (`privacidade.html`). Links antigos `index.html#/atlas/...` são redirecionados para o atlas.
