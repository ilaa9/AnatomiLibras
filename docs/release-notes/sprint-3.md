# Release notes — Sprint 3: Atlas anatômico 3D

**Versão:** v0.3.0-sprint3 · **Data:** 01/12/2026 · **Status:** entregue para validação

## Resumo

O AnatomiLibras ganhou o atlas anatômico 3D interativo: o estudante escolhe um sistema do corpo,
gira e amplia o modelo, seleciona uma estrutura e vê nome, descrição, termo do glossário e a situação
do sinal em LIBRAS. Toda a funcionalidade também está disponível por uma lista de estruturas
pesquisável, para quem não usa o modelo 3D.

**Demonstração online:** https://ilaa9.github.io/AnatomiLibras/ — versão estática e somente leitura, gerada por
`python scripts/build_static.py` e publicada na branch `gh-pages`. A versão com servidor (Flask) continua sendo a de referência.

## Novidades (histórias do backlog)

| ID | História | Situação |
| --- | --- | --- |
| 3.1 | Girar, ampliar e mover o modelo | Entregue. Mouse, toque (arrastar e pinça) e teclado; botão "Restaurar vista". A meta de 30 fps em celular **não foi medida** (veja Pendências). |
| 3.2 | Escolher o sistema do corpo | Entregue. Os 8 sistemas aparecem no seletor; 3 têm modelo e 5 mostram o aviso "Ainda não há modelo 3D licenciado". Camadas por estrutura (ligar/desligar) na lista. |
| 3.3 | Selecionar estrutura e ver nome e descrição | Entregue. Clique, toque ou lista; painel anunciado a leitores de tela (região `aria-live`). |
| 3.4 | Abrir o sinal em LIBRAS da estrutura | Entregue como **mecanismo**. Sem vídeo cadastrado, o painel diz "Sinal em LIBRAS ainda não disponível". Nenhum sinal foi criado ou simulado. |
| 3.5 | Alternativa em lista, sem WebGL | Entregue. O visualizador usa Canvas 2D (não exige WebGL) e todas as estruturas estão numa lista com busca sem acento. |
| 3.6 | Registrar a licença de cada modelo | Entregue. Autor, fonte e licença são obrigatórios (validação no código e restrição no banco); créditos visíveis na página e em `/api/credits`. |

### Conteúdo do atlas

| Sistema | Estruturas |
| --- | --- |
| Esquelético | 27 (crânio, mandíbula, coluna, esterno, costelas, clavículas, escápulas, úmeros, rádios, ulnas, ossos do quadril, sacro, fêmures, patelas, tíbias, fíbulas) |
| Muscular | 12 (peitoral maior, deltoide, bíceps braquial, reto do abdome, quadríceps femoral, gastrocnêmio; direito e esquerdo) |
| Cardiovascular | 7 (coração, aorta, veias cavas superior e inferior, artérias ilíacas comuns, artérias femorais) |
| Nervoso, respiratório, digestório, urinário, reprodutor | Sem modelo (aviso exibido) |

Cada estrutura está ligada a um termo do glossário (28 termos; lado direito e esquerdo compartilham o mesmo termo).

### API nova

`GET /api/systems` · `GET /api/systems/<sistema>/atlas` · `GET /api/structures?q=&system=` ·
`GET /api/structures/<estrutura>` · `GET /api/terms/<termo>` · `GET /api/credits` · `GET /api/health`

## Como executar e testar

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m backend.app          # http://127.0.0.1:5000
python -m pytest               # testes de API e dados
# teste no navegador (precisa de Playwright e Chrome):
NODE_PATH=<node_modules> node tests/e2e.mjs http://127.0.0.1:5000
```

Link direto para uma estrutura: `/#/atlas/esqueletico/femur-direito`.

## O que foi testado

- **21 testes automatizados de API e dados** (pytest): sistemas, atlas, detalhe de estrutura, termo sem vídeo,
  termo com vídeo provisório, obrigatoriedade de licença, geometria válida, lado direito em x negativo,
  cabeçalhos de segurança. Resultado: 21 aprovados.
- **31 verificações no navegador** (Chrome headless): desenho do modelo, clique que seleciona o crânio, seleção por lista,
  teclado (setas, +, −, 0), botões, arrastar, roda do mouse, camadas, busca, troca de sistema, aviso de sistema sem modelo,
  créditos, link direto, lista disponível sem Canvas 2D, 360 px sem rolagem horizontal, alvos de toque de 44 px,
  console sem erros. Resultado: 31 aprovadas.
- **Contraste** calculado para os pares de cores do texto e da interface: todos acima de 4,5:1 (texto) e 3:1 (bordas e
  elementos gráficos); o menor é o coração sobre o fundo do modelo (3,3:1), com o nome também na lista.

## Pendências e limitações conhecidas

1. **Sprints 1 e 2 não existem ainda.** Não há login, perfis nem instituições; o atlas é público. O glossário só tem
   leitura pela API e pelo painel do atlas; cadastro, busca e filtros do glossário são da Sprint 2.
2. **Nenhum sinal em LIBRAS está disponível.** Nenhum vídeo foi cadastrado, então todos os termos aparecem como
   "ainda não disponível". O player de vídeo e os selos "provisório" e "validado" estão implementados e testados por API.
3. **Modelos esquemáticos, não anatômicos de referência.** São formas simples geradas por código (licença CC0-1.0), sem mãos,
   pés, vértebras individuais ou detalhes ósseos. Servem para validar o fluxo, não para estudo clínico.
4. **Textos de anatomia sem revisão docente.** Definições e descrições foram redigidas pela equipe e precisam da
   revisão de um professor de Anatomia antes do uso em sala.
5. **Desempenho em celular não medido.** Os testes rodaram em Chrome headless de computador (cerca de 10 mil triângulos no esqueleto).
6. **Acessibilidade verificada só de forma automatizada e por inspeção.** Não houve teste com leitor de tela real nem com
   usuários surdos; a auditoria completa (WCAG 2.2 AA) e a sessão de usabilidade estão na Sprint 6.
7. **Seleção por teclado no modelo 3D não existe**; a alternativa acessível é a lista de estruturas.

## Decisões técnicas e desvios do backlog

| Backlog | Entregue | Motivo | Plano |
| --- | --- | --- | --- |
| three.js + modelos glTF | Visualizador próprio em Canvas 2D, com geometria procedural | O ambiente de desenvolvimento não tinha acesso à internet (sem instalar pacotes nem baixar modelos licenciados) | Trocar o renderizador por three.js e importar glTF licenciados mantendo a API e o modelo de dados |
| Node.js + PostgreSQL | Python/Flask + SQLite | Mesmo motivo: só havia essas ferramentas instaladas | Migrar para a stack aprovada após a sua validação; o esquema SQL e a API REST são portáveis |
| React + TypeScript | JavaScript puro (módulos ES) | Mesmo motivo | Avaliar junto com a decisão de stack |

## Licenças e créditos

Todos os modelos desta versão são originais do projeto: autor "Equipe AnatomiLibras", fonte
`backend/atlas_data.py`, licença [CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.pt-br).
Nenhum modelo de terceiros foi usado. Sem dependências de front-end; back-end depende apenas de Flask (BSD-3-Clause).

## Próximos passos sugeridos

1. Validar a stack e confirmar se a migração para React/Node/PostgreSQL deve ocorrer antes da Sprint 4.
2. Implementar a Sprint 2 (cadastro e consulta de termos, upload de vídeos, selos de validação).
3. Contatar colaboradores surdos e especialistas em LIBRAS para os primeiros sinais validados.
4. Escolher modelos 3D abertos com licença verificada para substituir os esquemáticos.
