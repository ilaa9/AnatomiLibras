"""Banco de dados SQLite do AnatomiLibras (sistemas, modelos, termos, contas, aulas e quizzes)."""
import json
import sqlite3
from pathlib import Path

from . import atlas_data

SCHEMA = """
CREATE TABLE IF NOT EXISTS systems (
    id        INTEGER PRIMARY KEY,
    slug      TEXT NOT NULL UNIQUE,
    name_pt   TEXT NOT NULL,
    position  INTEGER NOT NULL
);

-- Todo modelo 3D exige fonte, autor e licença (história 3.6).
CREATE TABLE IF NOT EXISTS models (
    id          INTEGER PRIMARY KEY,
    system_id   INTEGER NOT NULL REFERENCES systems(id),
    title       TEXT NOT NULL CHECK (length(trim(title)) > 0),
    author      TEXT NOT NULL CHECK (length(trim(author)) > 0),
    source      TEXT NOT NULL CHECK (length(trim(source)) > 0),
    license     TEXT NOT NULL CHECK (length(trim(license)) > 0),
    license_url TEXT,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Termos do glossário. O sinal em LIBRAS só aparece com vídeo cadastrado e nunca é
-- gerado automaticamente. "demonstracao" = cartão de demonstração, que NÃO é um sinal.
-- "validado" exige quem validou e o perfil do validador.
CREATE TABLE IF NOT EXISTS terms (
    id               INTEGER PRIMARY KEY,
    slug             TEXT NOT NULL UNIQUE,
    name_pt          TEXT NOT NULL,
    definition       TEXT NOT NULL,
    system_id        INTEGER NOT NULL REFERENCES systems(id),
    sign_status      TEXT NOT NULL DEFAULT 'sem_video'
                     CHECK (sign_status IN ('sem_video', 'demonstracao', 'provisorio', 'validado')),
    video_url        TEXT,
    image_url        TEXT,
    image_alt        TEXT,
    validated_by     TEXT,
    validator_profile TEXT CHECK (validator_profile IS NULL OR validator_profile IN ('pessoa_surda', 'especialista_libras', 'ambos')),
    validated_at     TEXT,
    updated_at       TEXT,
    CHECK (sign_status = 'sem_video' OR video_url IS NOT NULL),
    CHECK (image_url IS NULL OR (image_alt IS NOT NULL AND length(trim(image_alt)) > 0)),
    CHECK (sign_status <> 'validado' OR (validated_by IS NOT NULL AND length(trim(validated_by)) > 0
                                          AND validator_profile IS NOT NULL))
);

-- Variações regionais do sinal (história 2.5): cada variante tem seu vídeo, região e validação.
CREATE TABLE IF NOT EXISTS sign_variants (
    id               INTEGER PRIMARY KEY,
    term_id          INTEGER NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    region           TEXT NOT NULL CHECK (length(trim(region)) > 0),
    video_url        TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'provisorio' CHECK (status IN ('provisorio', 'validado')),
    validated_by     TEXT,
    validator_profile TEXT CHECK (validator_profile IS NULL OR validator_profile IN ('pessoa_surda', 'especialista_libras', 'ambos')),
    validated_at     TEXT,
    notes            TEXT,
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (term_id, region),
    CHECK (status <> 'validado' OR (validated_by IS NOT NULL AND length(trim(validated_by)) > 0
                                     AND validator_profile IS NOT NULL))
);

-- Histórico de alterações dos termos (história 2.3).
CREATE TABLE IF NOT EXISTS term_history (
    id       INTEGER PRIMARY KEY,
    term_id  INTEGER NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor    TEXT NOT NULL,
    action   TEXT NOT NULL,
    summary  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_term ON term_history(term_id, id);

CREATE TABLE IF NOT EXISTS structures (
    id          INTEGER PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,
    model_id    INTEGER NOT NULL REFERENCES models(id),
    system_id   INTEGER NOT NULL REFERENCES systems(id),
    term_id     INTEGER REFERENCES terms(id),
    name_pt     TEXT NOT NULL,
    description TEXT NOT NULL,
    color       TEXT NOT NULL,
    geometry    TEXT NOT NULL,
    position    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_structures_system ON structures(system_id, position);
-- Sprint 5: instituições, turmas, contas, acompanhamento e suporte -------------------
CREATE TABLE IF NOT EXISTS institutions (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 3 AND 120),
    code        TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS classes (
    id             INTEGER PRIMARY KEY,
    institution_id INTEGER NOT NULL REFERENCES institutions(id) ON DELETE CASCADE,
    name           TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 2 AND 120),
    code           TEXT NOT NULL UNIQUE,
    teacher_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    active         INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 2 AND 120),
    email          TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('estudante', 'professor', 'administrador')),
    institution_id INTEGER NOT NULL REFERENCES institutions(id) ON DELETE CASCADE,
    class_id       INTEGER REFERENCES classes(id) ON DELETE SET NULL,
    active         INTEGER NOT NULL DEFAULT 1,
    must_change    INTEGER NOT NULL DEFAULT 0,
    consent_at     TEXT,
    created_at     TEXT NOT NULL,
    last_login     TEXT
);
CREATE INDEX IF NOT EXISTS idx_users_inst ON users(institution_id, role);
CREATE TABLE IF NOT EXISTS events (
    id       INTEGER PRIMARY KEY,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind     TEXT NOT NULL CHECK (kind IN ('termo', 'estrutura')),
    ref      TEXT NOT NULL,
    at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id, at);
-- resultados de atividades (alimentados pelos quizzes da Sprint 4)
CREATE TABLE IF NOT EXISTS results (
    id        INTEGER PRIMARY KEY,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    activity  TEXT NOT NULL CHECK (length(trim(activity)) BETWEEN 2 AND 120),
    theme     TEXT NOT NULL,
    score     INTEGER NOT NULL CHECK (score >= 0),
    max_score INTEGER NOT NULL CHECK (max_score > 0 AND score <= max_score),
    at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_results_user ON results(user_id, at);
-- pedidos de recuperação de senha: o token só existe depois de gerado (guarda-se apenas o hash)
CREATE TABLE IF NOT EXISTS password_resets (
    id           INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   TEXT UNIQUE,
    status       TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'link_gerado', 'usado')),
    requested_at TEXT NOT NULL,
    expires_at   TEXT,
    used_at      TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    institution_id INTEGER REFERENCES institutions(id) ON DELETE SET NULL,
    kind           TEXT NOT NULL CHECK (kind IN ('duvida', 'sugestao', 'problema', 'comunidade_surda')),
    message        TEXT NOT NULL CHECK (length(trim(message)) BETWEEN 5 AND 2000),
    contact        TEXT,
    status         TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'em_andamento', 'respondido')),
    reply          TEXT,
    created_at     TEXT NOT NULL,
    answered_at    TEXT
);
-- Sprint 4: videoaulas e quizzes ---------------------------------------------------
-- institution_id nulo = conteúdo da plataforma (somente leitura pela API); preenchido = conteúdo de uma instituição.
-- O vídeo da aula e a janela de LIBRAS são separados: a janela segue as mesmas regras de validação do glossário
-- (nenhum sinal é gerado; "demonstracao" não é um sinal; "validado" exige quem validou e o perfil).
CREATE TABLE IF NOT EXISTS lessons (
    id               INTEGER PRIMARY KEY,
    slug             TEXT NOT NULL UNIQUE,
    title            TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 3 AND 140),
    summary          TEXT NOT NULL CHECK (length(trim(summary)) BETWEEN 10 AND 600),
    system_id        INTEGER NOT NULL REFERENCES systems(id),
    level            TEXT NOT NULL DEFAULT 'introdutorio' CHECK (level IN ('introdutorio', 'intermediario', 'avancado')),
    duration_min     INTEGER NOT NULL DEFAULT 5 CHECK (duration_min BETWEEN 1 AND 240),
    objectives       TEXT NOT NULL DEFAULT '[]',
    transcript       TEXT,
    video_url        TEXT,
    video_status     TEXT NOT NULL DEFAULT 'sem_video' CHECK (video_status IN ('sem_video', 'demonstracao', 'publicado')),
    captions_url     TEXT,
    libras_url       TEXT,
    libras_status    TEXT NOT NULL DEFAULT 'sem_video' CHECK (libras_status IN ('sem_video', 'demonstracao', 'provisorio', 'validado')),
    libras_validated_by      TEXT,
    libras_validator_profile TEXT CHECK (libras_validator_profile IS NULL OR libras_validator_profile IN ('pessoa_surda', 'especialista_libras', 'ambos')),
    libras_validated_at      TEXT,
    institution_id   INTEGER REFERENCES institutions(id) ON DELETE CASCADE,
    author_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    published        INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL,
    CHECK (video_status = 'sem_video' OR video_url IS NOT NULL),
    CHECK (captions_url IS NULL OR video_url IS NOT NULL),
    CHECK (libras_status = 'sem_video' OR libras_url IS NOT NULL),
    CHECK (libras_status <> 'validado' OR (libras_validated_by IS NOT NULL AND length(trim(libras_validated_by)) > 0
                                           AND libras_validator_profile IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_lessons_system ON lessons(system_id, published);
CREATE TABLE IF NOT EXISTS lesson_chapters (
    id        INTEGER PRIMARY KEY,
    lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    position  INTEGER NOT NULL,
    title     TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 2 AND 120),
    start_s   INTEGER NOT NULL DEFAULT 0 CHECK (start_s >= 0),
    body      TEXT NOT NULL CHECK (length(trim(body)) BETWEEN 5 AND 2000)
);
CREATE INDEX IF NOT EXISTS idx_chapters_lesson ON lesson_chapters(lesson_id, position);
CREATE TABLE IF NOT EXISTS lesson_terms (
    lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    term_id   INTEGER NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    PRIMARY KEY (lesson_id, term_id)
);
CREATE TABLE IF NOT EXISTS lesson_progress (
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id    INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    position_s   INTEGER NOT NULL DEFAULT 0 CHECK (position_s >= 0),
    completed_at TEXT,
    updated_at   TEXT NOT NULL,
    PRIMARY KEY (user_id, lesson_id)
);
CREATE TABLE IF NOT EXISTS quizzes (
    id             INTEGER PRIMARY KEY,
    slug           TEXT NOT NULL UNIQUE,
    title          TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 3 AND 120),
    description    TEXT NOT NULL CHECK (length(trim(description)) BETWEEN 5 AND 600),
    system_id      INTEGER NOT NULL REFERENCES systems(id),
    lesson_id      INTEGER REFERENCES lessons(id) ON DELETE SET NULL,
    pass_percent   INTEGER NOT NULL DEFAULT 60 CHECK (pass_percent BETWEEN 0 AND 100),
    shuffle        INTEGER NOT NULL DEFAULT 1,
    institution_id INTEGER REFERENCES institutions(id) ON DELETE CASCADE,
    author_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    published      INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id          INTEGER PRIMARY KEY,
    quiz_id     INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('unica', 'multipla', 'verdadeiro_falso')),
    prompt      TEXT NOT NULL CHECK (length(trim(prompt)) BETWEEN 5 AND 500),
    explanation TEXT NOT NULL CHECK (length(trim(explanation)) BETWEEN 5 AND 800),
    term_id     INTEGER REFERENCES terms(id) ON DELETE SET NULL,
    -- pergunta interpretada em LIBRAS (estados: sem_video, provisorio, validado) e pergunta "reconheça o sinal"
    libras_url  TEXT,
    libras_status TEXT NOT NULL DEFAULT 'sem_video',
    libras_validated_by TEXT,
    libras_validator_profile TEXT,
    libras_validated_at TEXT,
    show_sign   INTEGER NOT NULL DEFAULT 0,
    -- associação entre sinal em LIBRAS e imagem: texto, sinal_imagem (vê o sinal, escolhe a imagem) ou imagem_sinal
    media_mode  TEXT NOT NULL DEFAULT 'texto'
);
CREATE INDEX IF NOT EXISTS idx_questions_quiz ON questions(quiz_id, position);
CREATE TABLE IF NOT EXISTS options (
    id          INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    text        TEXT NOT NULL CHECK (length(trim(text)) BETWEEN 1 AND 200),
    is_correct  INTEGER NOT NULL DEFAULT 0,
    term_id     INTEGER REFERENCES terms(id) ON DELETE SET NULL   -- opção que é a imagem ou o sinal de um termo
);
CREATE INDEX IF NOT EXISTS idx_options_question ON options(question_id, position);
-- cada tentativa guarda o que foi respondido (por pergunta) para o professor ver as questões mais erradas
CREATE TABLE IF NOT EXISTS attempts (
    id        INTEGER PRIMARY KEY,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    quiz_id   INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    score     INTEGER NOT NULL CHECK (score >= 0),
    max_score INTEGER NOT NULL CHECK (max_score > 0 AND score <= max_score),
    passed    INTEGER NOT NULL,
    answers   TEXT NOT NULL,
    at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_user ON attempts(user_id, quiz_id, at);
CREATE INDEX IF NOT EXISTS idx_attempts_quiz ON attempts(quiz_id, at);
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


_TERM_COLUMNS = {
    "image_url": "TEXT", "image_alt": "TEXT", "validated_by": "TEXT",
    "validator_profile": "TEXT", "validated_at": "TEXT", "updated_at": "TEXT",
}


_QUESTION_COLUMNS = {
    "libras_url": "TEXT", "libras_status": "TEXT NOT NULL DEFAULT 'sem_video'", "libras_validated_by": "TEXT",
    "libras_validator_profile": "TEXT", "libras_validated_at": "TEXT", "show_sign": "INTEGER NOT NULL DEFAULT 0",
    "media_mode": "TEXT NOT NULL DEFAULT 'texto'",
}


def init_db(conn):
    conn.executescript(SCHEMA)
    # migração de bancos criados na Sprint 3 (a tabela terms ganhou colunas)
    existing = {r["name"] for r in conn.execute("PRAGMA table_info(terms)")}
    for col, typ in _TERM_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE terms ADD COLUMN {col} {typ}")
    # migração: perguntas ganharam LIBRAS na Sprint 4
    qcols = {r["name"] for r in conn.execute("PRAGMA table_info(questions)")}
    for col, typ in _QUESTION_COLUMNS.items():
        if qcols and col not in qcols:
            conn.execute(f"ALTER TABLE questions ADD COLUMN {col} {typ}")
    ocols = {r["name"] for r in conn.execute("PRAGMA table_info(options)")}
    if ocols and "term_id" not in ocols:
        conn.execute("ALTER TABLE options ADD COLUMN term_id INTEGER REFERENCES terms(id) ON DELETE SET NULL")
    conn.commit()


def get_db():
    """Conexão por requisição (Flask)."""
    from flask import current_app, g
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def register_model(conn, *, system_slug, title, author, source, license, license_url=None):
    """Cadastra um modelo 3D. Falha se fonte, autor ou licença estiverem vazios."""
    for label, value in (("título", title), ("autor", author), ("fonte", source), ("licença", license)):
        if not value or not str(value).strip():
            raise ValueError(f"Modelo sem {label}: o cadastro exige título, autor, fonte e licença.")
    row = conn.execute("SELECT id FROM systems WHERE slug = ?", (system_slug,)).fetchone()
    if row is None:
        raise ValueError(f"Sistema desconhecido: {system_slug}")
    cur = conn.execute(
        "INSERT INTO models (system_id, title, author, source, license, license_url) VALUES (?,?,?,?,?,?)",
        (row["id"], title.strip(), author.strip(), source.strip(), license.strip(), license_url),
    )
    return cur.lastrowid


def seed(conn):
    """Carga inicial idempotente com os dados demonstrativos do atlas."""
    if conn.execute("SELECT COUNT(*) FROM systems").fetchone()[0]:
        return
    for pos, (slug, name) in enumerate(atlas_data.SYSTEMS):
        conn.execute("INSERT INTO systems (slug, name_pt, position) VALUES (?,?,?)", (slug, name, pos))
    sys_id = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM systems")}

    model_id = {}
    for slug, meta in atlas_data.MODELS.items():
        model_id[slug] = register_model(conn, system_slug=slug, **meta)

    # Mídia de demonstração (backend/static/demo): cartões que NÃO são sinais de LIBRAS e imagens do modelo 3D.
    demo = Path(__file__).parent / "static" / "demo"
    first_structure = {}
    for st in atlas_data.STRUCTURES:
        first_structure.setdefault(st["term"], st["name"])

    term_id = {}
    for t in atlas_data.TERMS.values():
        video = f"/static/demo/{t['slug']}.mp4" if (demo / f"{t['slug']}.mp4").exists() else None
        image = f"/static/demo/{t['slug']}.jpg" if (demo / f"{t['slug']}.jpg").exists() else None
        alt = f"Modelo 3D esquemático com {first_structure[t['slug']].lower()} em destaque na cor amarela." if image else None
        cur = conn.execute(
            "INSERT INTO terms (slug, name_pt, definition, system_id, sign_status, video_url, image_url, image_alt)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (t["slug"], t["name"], t["definition"], sys_id[t["system"]],
             "demonstracao" if video else "sem_video", video, image, alt),
        )
        term_id[t["slug"]] = cur.lastrowid

    for pos, s in enumerate(atlas_data.STRUCTURES):
        conn.execute(
            "INSERT INTO structures (slug, model_id, system_id, term_id, name_pt, description, color, geometry, position)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (s["slug"], model_id[s["system"]], sys_id[s["system"]], term_id[s["term"]], s["name"],
             s["description"], s["color"], json.dumps(s["geometry"], separators=(",", ":")), pos),
        )
    conn.commit()
