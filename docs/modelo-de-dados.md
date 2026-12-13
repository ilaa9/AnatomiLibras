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
- **Acompanhamento:** `events` (termos e estruturas consultados), `results` (resultados de atividades; alimentada pelos quizzes da Sprint 4).
- **Recuperação de senha (Sprint 1):** `password_resets` — `token_hash` (SHA-256; o token nunca é guardado), `status` (`pendente`, `link_gerado`, `usado`), `expires_at`, `used_at`.
- **Suporte:** `feedback` (dúvida, sugestão, problema, comunidade surda).

## Regras de integridade

- Excluir um usuário apaga seus `events`, `results` e `password_resets` (cascata); mensagens de `feedback` perdem a ligação com a pessoa.
- Excluir uma turma não apaga os alunos (`class_id` vira nulo).
- E-mail único sem diferenciar maiúsculas.
- Notas: `0 ≤ score ≤ max_score`.
