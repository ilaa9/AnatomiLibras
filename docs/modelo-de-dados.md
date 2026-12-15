# Modelo de dados

Fonte da verdade: `backend/db.py`. Banco SQLite com chaves estrangeiras ativas.

```mermaid
erDiagram
    systems ||--o{ structures : possui
    systems ||--o{ models : "tem modelo 3D"
    systems ||--o{ terms : classifica
    terms ||--o{ sign_variants : "variações do sinal"
    terms ||--o{ term_history : "histórico"
    institutions ||--o{ classes : tem
    institutions ||--o{ users : "vincula"
    classes ||--o{ users : "turma"
    users ||--o{ events : "acessos"
    users ||--o{ results : "resultados"
    users ||--o{ password_resets : "recuperação"
    institutions ||--o{ feedback : recebe
    users ||--o{ feedback : envia
```

## Grupos de tabelas

- **Conteúdo (Sprints 2 e 3):** `systems`, `models` (autor, fonte e licença obrigatórios), `structures`, `terms`, `sign_variants` (situação do sinal: sem vídeo, provisório, demonstração, validado), `term_history`.
- **Contas e instituições (Sprints 1 e 5):** `institutions` (código `INST-…`), `classes` (código `TURMA-…`), `users` (papel, instituição, turma, `must_change`, `consent_at`).
- **Videoaulas e quizzes (Sprint 4):** `lessons` (vídeo e legendas com estado `sem_video`/`demonstracao`/`publicado`; janela de LIBRAS com estado próprio `sem_video`/`demonstracao`/`provisorio`/`validado`, validador e perfil; `institution_id` nulo = conteúdo da plataforma, somente leitura), `lesson_chapters`, `lesson_terms` (ligação com o glossário), `lesson_progress` (posição e conclusão por usuário), `quizzes`, `questions` (única, múltipla ou verdadeiro/falso, com explicação, termo para revisão, janela de LIBRAS própria com os mesmos estados e `show_sign` para reconhecer o sinal), `options` (`term_id` liga a opção ao sinal ou à imagem de um termo nas perguntas de associação; `questions.media_mode` = texto, sinal_termo, termo_sinal, modelo_termo, modelo_sinal, sinal_imagem ou imagem_sinal; a coluna de resposta certa nunca sai nas rotas públicas) e `attempts` (pontuação e acertos por pergunta).
- **Acompanhamento:** `events` (termos e estruturas consultados), `results` (resultados de atividades; alimentada pelos quizzes: cada tentativa de estudante grava também uma linha aqui).
- **Recuperação de senha (Sprint 1):** `password_resets` — `token_hash` (SHA-256; o token nunca é guardado), `status` (`pendente`, `link_gerado`, `usado`), `expires_at`, `used_at`.
- **Suporte:** `feedback` (dúvida, sugestão, problema, comunidade surda).

## Regras de integridade

- Excluir um usuário apaga seus `events`, `results` e `password_resets` (cascata); mensagens de `feedback` perdem a ligação com a pessoa.
- Excluir uma turma não apaga os alunos (`class_id` vira nulo).
- E-mail único sem diferenciar maiúsculas.
- Notas: `0 ≤ score ≤ max_score`.
