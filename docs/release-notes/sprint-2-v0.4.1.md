# Release notes — Sprint 2 · v0.4.1 (glossário com mídia de demonstração)

## O que mudou
O glossário mostrava só a lista de termos. Agora cada um dos 28 termos tem:
- **Vídeo de demonstração** no player (velocidade 0,5×/0,75×/1× e repetição), com a faixa "VÍDEO DE DEMONSTRAÇÃO" e o texto **"Isto NÃO é um sinal em LIBRAS"**;
- **Imagem ilustrativa** com texto alternativo, gerada do próprio atlas 3D (estrutura em destaque; modelo original, CC0).

## Nova situação do sinal: `demonstracao`
Rótulo: "Vídeo de demonstração (não é um sinal em LIBRAS)". Aviso em destaque na página do termo.
- Nenhum sinal foi inventado. Os vídeos são cartões de texto gerados por `scripts/make_demo_media.py`.
- Um vídeo de demonstração **não pode** virar "provisório" ou "validado" pela gestão (422); só o envio de um vídeo real troca a situação (entra como provisório, sem validação).
- A demonstração fica em `backend/static/demo/` e nunca é apagada pela gestão.

## Testes
pytest 44/44 · e2e atlas 31/31 · e2e glossário 47/47 (servidor com gestão) e 25/25 (versão estática).

## Pendente
Gravar os sinais reais e validá-los com pessoas surdas e especialistas em LIBRAS (substituem a demonstração pelo painel de gestão).

## Correção v0.4.2
Toque no termo agora abre a página sem depender do evento `hashchange` (relato: "toco no termo e não acontece nada" no Chrome do Android); script com versão na URL para evitar cache antigo.
