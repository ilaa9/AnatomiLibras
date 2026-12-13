# Release notes — Sprint 1 (v0.7.0): estrutura, autenticação e identidade visual

## O que foi desenvolvido
- **Identidade visual nova:** fontes arredondadas (Nunito e Fredoka), paleta mais viva, cores próprias para cada sistema do corpo, botões em pílula, cabeçalho em degradê. Ver `docs/identidade-visual.md`.
- **Estrutura e navegação:** nova **página inicial**; o atlas passou para `atlas.html` (links antigos redirecionam); menu e rodapé únicos em todas as páginas; página de **privacidade (LGPD)**.
- **Autenticação e perfis:** cadastro, login, perfis (estudante, professor, administrador), vínculo à instituição e à turma por código (desde a Sprint 5), agora com:
  - **recuperação de senha** ("Esqueci minha senha"): por e-mail se houver SMTP configurado; senão o administrador da instituição gera um link de uso único (24 h); comando `manage senha` para o operador;
  - **edição do nome** e **download dos próprios dados**;
  - link para o aviso de privacidade no cadastro.
- **Documentação de arquitetura:** `docs/arquitetura.md`, `docs/modelo-de-dados.md`.

## O que foi testado
- 98 testes automatizados de API/dados (11 novos para perfil, exportação e recuperação: resposta genérica, escopo por instituição, uso único, expiração, SMTP simulado, limite de tentativas, comando `senha`).
- Navegador (Chrome): atlas 31/31, glossário 53/53 (servidor) e 31/31 (estático), painéis 31/31 (servidor) e 11/11 (estático), Sprint 1 21/21 (home, menu, rodapé, fontes, redirecionamento, recuperação completa, perfil).
- Auditoria de contraste: 14 telas × 2 larguras, sem falhas.

## Pendências e limitações
- **E-mail real não foi testado** (sem servidor SMTP no ambiente); o envio foi validado com simulação. Sem SMTP, a recuperação depende do administrador.
- Pilha diferente do backlog (Flask/SQLite em vez de React/Node/PostgreSQL): **aguarda sua decisão**.
- Controlador, encarregado (DPO) e prazo de retenção no aviso de privacidade: **a definir pela instituição**.
- Na versão do GitHub Pages não há login real (painéis com dados fictícios).
- Teste com leitores de tela e com pessoas surdas: previsto para a Sprint 6.
- Sprint 4 (videoaulas e quizzes) e Sprint 6 ainda não feitas; sinais em LIBRAS reais seguem pendentes de validação (nada foi inventado).
