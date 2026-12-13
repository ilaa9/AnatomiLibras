# Release notes — v0.5.0 · Animação 3D de demonstração (avatar)

## O que há de novo
Na página de cada termo do glossário, a seção **"Animação 3D (demonstração)"** mostra um avatar 3D que levanta o braço direito, abre a mão e gira o punho.
- Controles: tocar/pausar, velocidade 0,5×, 0,75× e 1×, repetir, barra de posição, girar o avatar (botões, arrastar ou setas do teclado).
- Acessível: o desenho tem descrição em texto, todos os controles têm 44 px ou mais e a animação **não toca sozinha** (respeita quem prefere menos movimento).
- Sem WebGL nem dependências: Canvas 2D, como o atlas.

## Importante
**Não é um sinal em LIBRAS.** O movimento é genérico e o aviso aparece na página, na descrição do avatar e no arquivo. Nenhum sinal foi inventado.

## Formato (`backend/static/demo/animacao-demonstracao.json`)
Quadros-chave com canais `flex`, `abd`, `cot`, `giro` e `curl` (graus; `curl` de 0 a 1), tempo em segundos e `"nao_e_sinal": true`. Licença CC0-1.0.
Sinais reais entrarão neste formato depois de capturados (movimento de sinalizantes surdos) e validados por pessoas surdas e especialistas.

## Limitações conhecidas
- O avatar tem só um braço animado, mãos simplificadas e sem expressão facial, que em LIBRAS faz parte do sinal. Um avatar de sinais reais exige esqueleto de mão completo e rosto.
- Todos os termos usam a mesma animação de demonstração.

## Testes
pytest 44 · e2e atlas 31 · e2e glossário 53 (servidor com gestão) e 31 (versão estática).
