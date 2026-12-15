# Release notes — Sprint 4 · v0.8.0 · Videoaulas e quizzes

Data: 14/12/2026 · Branch `main` · Demonstração: https://ilaa9.github.io/AnatomiLibras/aulas.html

## Objetivo
Oferecer aulas em vídeo acessíveis (legendas, transcrição e espaço para interpretação em LIBRAS) e quizzes com retorno imediato, ligados ao glossário e aos painéis.

## O que foi desenvolvido

### Videoaulas (`aulas.html`)
- **6 videoaulas de partida**, uma por tema (esqueleto axial, esqueleto apendicular, músculos do tronco e ombro, músculos dos membros, coração e grandes vasos, circulação dos membros inferiores), cada uma com objetivos de aprendizagem, 4 a 5 capítulos e termos do glossário relacionados.
- **Lista** com busca (sem acento), filtros por sistema e nível, selos de situação (vídeo, legendas, janela de LIBRAS) e progresso de quem está conectado.
- **Página da aula:** player com velocidade (0,5× a 1,25×), legendas (WebVTT) ligáveis, opção de legenda grande, capítulos que levam ao trecho do vídeo (com `aria-current`), texto de cada capítulo, transcrição completa, links para os termos do glossário e chamada para o quiz da aula.
- **Janela de LIBRAS separada do vídeo da aula**, com as mesmas regras do glossário: *sem vídeo*, *demonstração*, *provisório* ou *validado*. Fica sincronizada com o vídeo principal, pode ser ampliada e, sem gravação, avisa com clareza que ainda não existe. **Nenhum sinal é gerado ou inventado.**
- **Progresso:** posição, "continuar de onde parou" e conclusão (no servidor para estudantes; no navegador na versão online).

### Quizzes (`quizzes.html`)
- **6 quizzes com 36 perguntas** (uma escolha, múltipla escolha e verdadeiro/falso), sem limite de tempo, com ordem embaralhada e envio só depois de responder tudo.
- **Correção no servidor:** as respostas certas nunca vão nas rotas públicas; respostas forjadas são recusadas (422). Cada pergunta vale 1 ponto, tudo ou nada.
- **Resultado:** nota, aprovado ou não, marcas ✓ / ✗ / – por pergunta, resposta certa, explicação e link para revisar o termo no glossário; histórico de tentativas e botão de refazer.
- Visitantes podem praticar (nada é guardado). Só tentativas de estudantes conectados são salvas, e também alimentam o painel.

### Quizzes de sinal, termo e 3D (protótipo)
- **3 quizzes** (esqueleto, músculos, coração e vasos), 6 perguntas cada, cobrindo os 6 formatos: **sinal → termo**, **termo → sinal**, **estrutura destacada no modelo 3D → termo**, **modelo 3D → sinal**, **sinal → imagem** e **imagem → sinal**. As alternativas em vídeo ou imagem aparecem como "Opção 1, 2, 3…".
- **Modelo 3D:** é o mesmo modelo do atlas, com uma estrutura destacada em dourado; gira com o dedo, mouse ou teclado, com botões de girar, aproximar e restaurar. O servidor entrega o modelo com nomes e códigos anonimizados, então nada revela a resposta.
- Os vídeos e imagens vêm do glossário (sinal e imagem do próprio termo); quando um sinal for trocado por um validado, as perguntas passam a usá-lo. Os arquivos vão por rotas próprias, para o endereço não entregar a resposta, e a posição da resposta certa varia.
- Na correção aparecem o termo, a imagem e o sinal, com o selo da situação.
- **Professores** criam perguntas desses 6 tipos no editor: escolhem o termo certo e as alternativas erradas; o sistema confere se cada termo tem o que a pergunta usa (sinal, imagem ou estrutura no atlas 3D).
- **Atenção (protótipo):** os vídeos de hoje são de demonstração e trazem o nome do termo escrito, e a animação 3D do avatar é a mesma para todos os termos, por isso **não foi usada** nas perguntas. A avaliação só passa a valer de verdade com sinais reais validados por pessoas surdas e especialistas.

### LIBRAS nos quizzes (diferencial do site)
- **Pergunta interpretada em LIBRAS:** cada pergunta tem uma janela de LIBRAS própria, ao lado do enunciado, com as mesmas regras das aulas (sem vídeo, provisório, validado). Professores enviam o vídeo como provisório; só o administrador valida, informando quem validou. Enquanto não houver gravação, a pergunta avisa isso.
- **Sinal do termo na correção:** depois de responder, cada pergunta ligada a um termo mostra o **sinal desse termo no glossário**, com o selo da situação dele (hoje, vídeo de demonstração, que não é sinal).
- **Pergunta "reconheça o sinal":** o enunciado mostra o sinal do termo e o estudante escolhe o termo certo. Só pode ser criada se o termo tiver sinal **provisório ou validado** (demonstração é recusada). O vídeo vai por uma rota própria para o endereço não revelar a resposta.
- Ainda **não há** nenhuma pergunta em LIBRAS gravada nem pergunta de reconhecer sinal publicada, porque não existem sinais reais no glossário. A estrutura está pronta para quando houver.

### Gestão de conteúdo (`conteudo.html`, professores e administradores)
- Criar, editar e excluir videoaulas e quizzes da própria instituição (rascunho por padrão); enviar vídeo MP4 (até 100 MB), legendas `.vtt` e a janela de LIBRAS (sempre entra como **provisória**).
- Somente o **administrador** marca a janela como **validada**, informando quem validou e o perfil (pessoa surda, especialista em LIBRAS ou ambos).
- Editor de quizzes com os três tipos de pergunta, explicação e termo de revisão. Não é possível publicar quiz sem perguntas.
- Conteúdo da plataforma é somente leitura; professor edita só o que criou; administrador edita tudo da instituição; não há acesso entre instituições.

### Painéis
- **Estudante:** videoaulas concluídas, quizzes aprovados, tentativas e "continuar de onde parou".
- **Professor:** por turma, média e aprovação de cada quiz, **perguntas que a turma mais erra** (da mais difícil para a mais fácil) e conclusão das videoaulas.
- Outras mudanças: menu com Videoaulas e Quizzes, página inicial, tutoriais em `suporte.html` e aviso de privacidade atualizados; exportação de dados da conta inclui progresso e tentativas.

## Segurança e privacidade
- Rotas de escrita exigem `X-Requested-With` (CSRF) e perfil adequado; permissões por perfil e por instituição testadas.
- Upload com validação de tipo e tamanho; legendas WebVTT validadas (≤ 512 KB).
- Dados novos (progresso e tentativas) entram na exportação e são apagados junto com a conta.

## Versão online (GitHub Pages)
Sem servidor: videoaulas e quizzes funcionam em modo leitura/prática. A correção ocorre no navegador (o arquivo exportado inclui as respostas para esse fim), o progresso fica no `localStorage` e nada vai para um servidor. A gestão de conteúdo explica que depende do servidor. Os painéis de exemplo mostram aprendizagem e quizzes com **dados fictícios**.

## Mídia de demonstração
Os vídeos das aulas são **clipes de demonstração gerados** (≈ 300 KB no total): mostram título, capítulo e texto, sem narração e **sem sinais em LIBRAS**, e dizem isso na tela. Servem para testar player, legendas e capítulos.

## Testes
- pytest: **141** (43 novos, incluindo LIBRAS e associação sinal/imagem nos quizzes: conteúdo inicial, respostas não vazam, correção, forja, CSRF, tentativas e painéis, progresso, permissões e isolamento, validação, uploads e estados da janela de LIBRAS, regras de quiz, análise do professor, exportação e exclusão de dados, exportação estática).
- e2e Sprint 4: **44** no servidor (`tests/e2e_sprint4.mjs`) e **12** na versão estática (`tests/e2e_sprint4_estatico.mjs`).
- Regressão: atlas 31/31, painéis 31/31 (servidor), Sprint 1 21/21. Auditoria de contraste sem problemas nas telas antigas e nas novas (aulas, aula, quizzes, quiz, resultado, gestão), em 1100 e 390 px.

## Limitações e pendências
1. **Falta conteúdo real:** as aulas e perguntas de partida precisam de revisão por professor de Anatomia; os vídeos são de demonstração, não aulas gravadas.
2. **As janelas de LIBRAS (aulas e perguntas) estão vazias** até haver gravações feitas e validadas por pessoas surdas e especialistas.
3. Revisar o texto de legendas e transcrições com a comunidade surda (leitura em português como segunda língua).
4. Não testado com leitores de tela reais nem com navegadores diferentes do Chrome; fica para a Sprint 6.
5. Teste de glossário e2e não foi repetido nesta sprint (nenhuma página do glossário foi alterada, só o menu).
6. Pendentes: Sprint 6, decisão de stack (Flask/SQLite × React/Node/PostgreSQL), criação de tags/releases (bloqueada neste ambiente).

## Avatar 3D × modelos 3D do atlas (v0.8.4)

Os quizzes "Sinal, termo e 3D" passaram a ter **9 perguntas**, incluindo três que correlacionam a **animação 3D genérica do avatar** com os **modelos 3D do atlas**:

- **Avatar → termo**: o avatar leva a mão direita até a região do corpo onde fica a estrutura; o estudante escolhe o termo.
- **Avatar → modelo 3D**: o estudante vê o avatar indicar a região e escolhe, entre 4 modelos 3D, o que destaca a estrutura correspondente.
- **Modelo 3D → avatar**: vê a estrutura destacada e escolhe, entre 4 animações do avatar, a que indica aquela região.

Como funciona: para cada termo, o servidor calcula a pose do braço do avatar (mesma geometria do player, com busca numérica) que leva a mão ao centro da estrutura 3D do termo e gera a animação (`/api/quizzes/<slug>/perguntas/<id>/avatar` e `/opcoes/<id>/avatar|modelo`). As respostas são anônimas (opções "Opção N", sem nomes) e a versão estática traz os mesmos JSON.

**Importante:** o movimento do avatar é uma **demonstração que indica uma região do corpo; NÃO é um sinal em LIBRAS** (avisado na tela). Os sinais reais continuam pendentes de gravação e validação por pessoas surdas.

Testes: pytest 142; e2e servidor 46; e2e estático 13.
