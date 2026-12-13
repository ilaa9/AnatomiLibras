# Release notes — Sprint 2: Glossário anatômico em LIBRAS

**Versão:** v0.4.0-sprint2 · **Data:** 13/12/2026 · **Status:** entregue para validação

> A Sprint 2 foi entregue depois da Sprint 3, por decisão de prioridade. As duas já estão integradas:
> o atlas 3D abre a página do termo e o glossário abre a estrutura no atlas.

## Resumo

O AnatomiLibras ganhou o glossário anatômico em LIBRAS: o estudante busca um termo, vê o sinal em destaque,
a definição e as variações regionais, e a equipe de gestão cadastra termos, envia vídeos e registra quem
validou cada sinal. **Nenhum sinal foi criado por nós:** todos os termos aparecem como "ainda não disponível"
até que um vídeo real seja enviado e validado.

**Demonstração online (somente leitura):** https://ilaa9.github.io/AnatomiLibras/glossario.html
A gestão exige o servidor e por isso não funciona na demonstração estática.

## Novidades (histórias do backlog)

| ID | História | Situação |
| --- | --- | --- |
| 2.1 | Ver um termo com nome, definição, sistema, imagem e vídeo do sinal | Entregue. Sinal em destaque antes da definição; player acessível por teclado, com velocidade (0,5×, 0,75×, 1×) e repetição; imagem com texto alternativo obrigatório. |
| 2.2 | Buscar termos e filtrar por sistema | Entregue. Busca sem acento e sem diferenciar maiúsculas, com prefixo do nome primeiro e depois prefixo de palavra; filtro pelos 8 sistemas. Medido: busca na API com 500 termos em menos de 1 s (teste automatizado). |
| 2.3 | Cadastrar e editar termos e enviar vídeos | Entregue. Formulários de criar e editar, envio de MP4 até 100 MB (formato conferido pelo conteúdo do arquivo), imagens até 5 MB, histórico de alterações. Protegido por token de gestão (veja Pendências). |
| 2.4 | Saber se o sinal foi validado | Entregue. Selos escritos: "ainda não disponível", "provisório" e "validado". Provisório mostra aviso; validado mostra quem validou e o perfil (pessoa surda, especialista em LIBRAS ou ambos). Todo vídeo novo entra como provisório e trocar o vídeo derruba a validação. |
| 2.5 | Registrar variações regionais do sinal | Entregue. Cada variante tem região, vídeo, observações e validação próprias, e aparece na página do termo. |
| 2.6 | Importar termos em lote por CSV | **Não entregue** (prioridade C). Veja Pendências. |

### Regras do produto garantidas no código e no banco

- Sem vídeo, não há sinal: a situação "provisório" ou "validado" exige vídeo cadastrado.
- "Validado" exige nome e perfil do validador (restrição do banco de dados e validação da API).
- Imagem exige texto alternativo (restrição do banco e da API).
- Nenhuma tradução ou sinal automático; nada de mídia de exemplo é distribuído com o sistema.

### API nova

Pública: `GET /api/terms?q=&system=` · `GET /api/terms/<termo>` (com variantes, imagem e estruturas do atlas) · `GET /media/<arquivo>`

Gestão (cabeçalho `Authorization: Bearer <token>`): `GET /api/admin/ping` · `POST /api/admin/terms` ·
`PUT /api/admin/terms/<termo>` · `POST` e `DELETE /api/admin/terms/<termo>/video` · `POST /api/admin/terms/<termo>/image` ·
`POST /api/admin/terms/<termo>/variants` · `PUT` e `DELETE /api/admin/terms/<termo>/variants/<id>` · `GET /api/admin/terms/<termo>/history`

### Páginas novas

`glossario.html` (busca, filtro e página do termo, com link direto `#/termo/<termo>`) e `admin.html` (gestão).
O menu principal liga Atlas 3D, Glossário e Gestão. Bancos criados na Sprint 3 são migrados automaticamente.

## Como executar e testar

```bash
pip install -r requirements.txt
ANATOMILIBRAS_ADMIN_TOKEN='um-token-longo-e-secreto' python -m backend.app   # http://127.0.0.1:5000
python -m pytest                                                              # 44 testes
# navegador (Playwright + Chrome); o 2º argumento liga os testes da gestão:
node tests/e2e_glossario.mjs http://127.0.0.1:5000 <token>
node tests/e2e.mjs http://127.0.0.1:5000
```

## O que foi testado

- **44 testes automatizados** (21 anteriores + 23 novos do glossário): busca e filtros, 500 termos em menos de 1 s,
  acesso negado sem token ou com token errado, gestão desativada sem token, criação e edição com histórico,
  upload de vídeo (formato, tamanho, substituição apagando o arquivo antigo), regra de validação, imagem com texto
  alternativo, ciclo das variantes regionais, restrições do banco e bloqueio de caminhos fora da pasta de mídia.
  Resultado: 44 aprovados.
- **45 verificações no navegador** (Chrome) do glossário e da gestão, com servidor: busca, filtros, página do termo,
  foco no título ao abrir, ligação com o atlas nos dois sentidos, token inválido, criação e edição de termo, envio de
  vídeo reproduzível (duração lida pelo navegador), velocidade e repetição, validação, imagem com texto alternativo,
  variante regional, histórico, remoções, 360 px sem rolagem horizontal e alvos de toque de 44 px.
  Na demonstração estática (somente leitura) rodam 24 verificações, todas aprovadas.
- **31 verificações do atlas** repetidas após a mudança: todas aprovadas, no servidor e na versão estática.
- **Contraste** das cores novas calculado: todos os pares de texto acima de 4,5:1 e bordas acima de 3:1.
- Os vídeos e imagens usados nos testes são um padrão de barras gerado pelo ffmpeg, só para testar o envio.
  Eles não fazem parte do repositório nem da demonstração.

## Pendências e limitações conhecidas

1. **Não há nenhum sinal em LIBRAS cadastrado.** O sistema está pronto para receber vídeos, mas a validação com pessoas
   surdas e especialistas precisa acontecer fora do código. Sem isso, o glossário mostra só definições.
2. **História 2.6 (importação por CSV) não foi feita.** Sugestão: entregar na Sprint 5 junto com a gestão de conteúdos.
   Enquanto isso, os termos entram um a um pela página de gestão.
3. **Proteção da gestão só por token.** Os perfis de estudante, professor e administrador (Sprint 1) ainda não existem.
   O token é um segredo único, sem identificação de quem agiu: o histórico registra "gestão (token)". Use apenas por
   HTTPS e guarde o token como uma senha. Não há limite de tentativas.
4. **Nome do validador é dado pessoal (LGPD).** Ele fica visível a todos no glossário. Antes de usar com validadores
   reais, é preciso registrar o consentimento deles e definir a política de privacidade (Sprint 1).
5. **Vídeos são conferidos só pelo tipo de arquivo (MP4), não pelo conteúdo completo.** Um MP4 com codec que o navegador
   não toca será aceito. Recomenda-se H.264. Também não há antivírus nem limite de armazenamento.
6. **Armazenamento local.** Vídeos e imagens ficam na pasta `uploads/` do servidor, sem cópia de segurança. O backlog
   previa armazenamento de objetos; a troca está prevista para a implantação institucional.
7. **Termos não podem ser excluídos** (só editados), e o endereço do termo não muda se o nome for alterado.
8. **Menos termos que o previsto.** O backlog sugeria cerca de 40 termos de demonstração; há 28, todos ligados às
   estruturas do atlas. Os textos ainda precisam de revisão por professor de Anatomia.
9. **Acessibilidade verificada de forma automatizada e por inspeção.** Sem teste com leitor de tela real nem com
   usuários surdos (Sprint 6). A gestão usa a janela de confirmação do navegador ao remover vídeos e variantes.
10. **A demonstração online é somente leitura.** O GitHub Pages não executa servidor, então a gestão e o envio de
    vídeos só funcionam rodando o sistema.

## Decisões técnicas

| Backlog | Entregue | Motivo |
| --- | --- | --- |
| Busca com full-text do PostgreSQL | Busca em Python (normalização de acentos) na API e no navegador | O banco continua SQLite (veja release notes da Sprint 3). Suficiente para milhares de termos. |
| Upload para armazenamento de objetos | Pasta local `uploads/` | Sem serviço externo neste ambiente; a rota `/media/` isola o acesso. |
| Player próprio com velocidade e repetição | Controles nativos do navegador mais botões de velocidade e caixa "Repetir" | Mantém teclado, legenda e tela cheia nativos. |

## Licenças e créditos

Sem novas dependências. O conteúdo dos termos (nomes e definições) foi redigido pela equipe. Nenhuma mídia de terceiros
é distribuída.

## Próximos passos sugeridos

1. Reunir os primeiros vídeos de sinais com colaboradores surdos e especialistas em LIBRAS e cadastrar pela gestão.
2. Definir o termo de consentimento dos validadores e o texto de privacidade.
3. Revisar as definições com um professor de Anatomia.
4. Decidir a stack definitiva antes da Sprint 4 (videoaulas), já que ela depende de armazenamento e legendas.
