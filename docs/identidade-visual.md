# Identidade visual (Sprint 1)

Pedido do projeto: **fontes mais arredondadas** e **cores mais variadas e brilhantes**, sem perder acessibilidade.

## Tipografia
- **Nunito** (texto) e **Fredoka** (títulos e botões): terminações arredondadas.
- Licença SIL Open Font License 1.1 (textos em `backend/static/fonts/`), reduzidas ao alfabeto latino e servidas pela própria origem (sem CDN, compatível com a CSP e com a LGPD).
- Corpo com 17 px (1,0625 rem); alvos de toque de pelo menos 44 px.

## Paleta
Base: texto `#1c1740`, fundo `#f6f3ff`, primária violeta `#5b34d6` (escura `#4724b8`), foco amarelo `#ffc83d`, mais azul, turquesa, verde, laranja, rosa e magenta para destaques.

Cores por sistema do corpo (brilhante / fundo suave / escura para texto):

| Sistema | Brilhante | Suave | Escura |
|---|---|---|---|
| Esquelético | `#ffc83d` | `#fff3c9` | `#a86b00` |
| Muscular | `#ff7aa2` | `#ffe4ec` | `#c4204f` |
| Nervoso | `#b79cff` | `#efe8ff` | `#6a3de8` |
| Cardiovascular | `#ff6b6b` | `#ffe3e3` | `#d12a2a` |
| Respiratório | `#4cc9f0` | `#dff5fd` | `#0a78a8` |
| Digestório | `#ff9f45` | `#ffe9d1` | `#b85a00` |
| Urinário | `#5fd68a` | `#dcf7e6` | `#13803f` |
| Reprodutor | `#f08cf5` | `#fbe3fd` | `#a21caf` |

## Regras de acessibilidade
- **A cor nunca é a única informação:** cada sistema aparece também com nome; o botão selecionado mostra "✓".
- Cores brilhantes são usadas em bordas, faixas e fundos; texto fica em cores escuras.
- Contraste mínimo 4,5:1 (3:1 para texto grande). Verificado automaticamente por `scripts/auditar_contraste.mjs` em 14 telas e 2 larguras (desktop e celular), incluindo painéis logados: **sem falhas** após os ajustes da Sprint 1 (links do glossário e botão "Excluir minha conta" foram corrigidos).
- Foco visível amarelo com contorno escuro; respeita `prefers-reduced-motion` e modo de alto contraste do sistema.
- Limite da auditoria: mede texto; não substitui revisão com pessoas surdas e teste com leitores de tela (Sprint 6).
