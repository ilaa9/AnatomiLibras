# Release notes — Sprint 5 · v0.6.0 · Painéis e gestão institucional

Data: 13/12/2026 · Branch `main` · Demonstração: https://ilaa9.github.io/AnatomiLibras/painel.html?demo=estudante

## Objetivo
Dar a estudantes, professores e administradores institucionais painéis para acompanhar a aprendizagem e gerir usuários, turmas e suporte.

## O que foi desenvolvido
- **Painel do estudante** (`painel.html`): termos e estruturas já vistos, progresso por sistema (barras `<progress>`), evolução e tabela de atividades, acessados recentemente e acesso rápido ao atlas e ao glossário.
- **Painel do professor**: só as turmas dele; resumo (estudantes, ativos em 7 dias, média), **conteúdos que precisam de reforço** (tema com média abaixo de 60%), sistemas menos acessados, tabela individual dos estudantes e materiais disponíveis.
- **Painel administrativo**: indicadores da instituição (usuários por perfil, ativos em 30 dias, acessos por dia, termos mais acessados, situação dos sinais), **gestão de usuários** (criar, ativar/desativar, senha temporária), **turmas** (criar, definir professor, encerrar), desempenho das turmas e **caixa de mensagens** com resposta e situação. A gestão de conteúdos continua na gestão do glossário (Sprint 2).
- **Canal de feedback e suporte** (`suporte.html`): tutoriais recolhíveis e formulário (dúvida, sugestão, problema técnico e avaliação da comunidade surda).
- **Contas mínimas necessárias** (parte da Sprint 1, que ainda não foi feita): login, cadastro de estudante por código de turma ou instituição, troca de senha e exclusão da conta (LGPD).
- Os acessos ao glossário e ao atlas passam a ser registrados quando há conta conectada.

## Segurança e privacidade
- Senhas com scrypt e sal; sessão em cookie HttpOnly e SameSite=Lax; `Cache-Control: no-store` nas rotas de conta.
- Rotas que alteram dados exigem cabeçalho `X-Requested-With` e conferem a origem (proteção contra CSRF).
- Limite de 5 tentativas de login em 10 minutos; mensagens de erro iguais para e-mail desconhecido e senha errada.
- Permissões por perfil: professor só vê as próprias turmas; administrador só vê a própria instituição; ninguém se remove como único administrador.
- Estudantes não escolhem o perfil no cadastro. Professores e administradores são criados por um administrador ou por `python -m backend.manage`.
- Senha temporária: aparece uma única vez e obriga a troca no primeiro acesso.
- LGPD: aviso de privacidade com aceite registrado, coleta mínima e exclusão da conta com todo o histórico.

## Como usar
```bash
python -m backend.manage instituicao "Nome da instituição"           # mostra o código de cadastro
python -m backend.manage admin --instituicao 1 --nome "Nome" --email a@b.br   # pede a senha no terminal
ANATOMILIBRAS_SECRET='segredo-longo' ANATOMILIBRAS_HTTPS=1 python -m backend.app
python -m backend.manage demo      # só para testes: cria dados FICTÍCIOS (senha demonstracao-123)
```

## Versão online (GitHub Pages)
Não há servidor, então login e cadastro não funcionam ali. Os três painéis aparecem com **dados fictícios**, sempre sinalizados, em `painel.html?demo=estudante|professor|administrador`. Nenhuma pessoa real aparece.

## Testes
pytest 87 (43 novos: senhas, sessão, CSRF, limite de tentativas, matriz de permissões, isolamento entre turmas e instituições, eventos, resultados, gestão, feedback, exclusão) · e2e dos painéis 31 (servidor) e 11 (estático) · atlas 31 · glossário 53 (servidor) e 31 (estático). Contraste das cores novas ≥ 8:1 no texto.

## Limitações e pendências
1. **Não há quizzes ainda (Sprint 4).** Os resultados chegam por `POST /api/resultados`, já pronto e validado, mas sem atividades de verdade os painéis reais mostram "ainda não concluiu atividades"; os números de desempenho que aparecem online são fictícios.
2. **Recuperação de senha por e-mail não existe** (precisa de servidor de e-mail). Hoje o administrador gera uma senha temporária.
3. A gestão de conteúdos do glossário segue protegida pelo token do servidor, e não pelo perfil de administrador. Unificar fica para a Sprint 6.
4. Mensagens feitas por visitantes sem conta aparecem para todos os administradores (a plataforma ainda tem uma instituição só).
5. O suporte técnico às instituições (canais e prazos) depende do contrato e está marcado como pendente na página.
6. Telas de Sprint 1 completas (e-mail verificado, cadastro de instituições pela interface) e a Sprint 4 seguem no backlog. Um painel de professor mais detalhado (por atividade e por termo) fica para depois.
7. Os gráficos usam SVG próprio e têm alternativa em tabela; falta teste com leitores de tela reais.
