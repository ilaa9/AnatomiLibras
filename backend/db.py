"""Banco de dados SQLite do AnatomiLibras (Sprint 3: sistemas, modelos, estruturas e termos)."""
import json
import sqlite3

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

-- Termos do glossário. O sinal em LIBRAS só aparece com vídeo cadastrado;
-- nenhum sinal é gerado automaticamente.
CREATE TABLE IF NOT EXISTS terms (
    id          INTEGER PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,
    name_pt     TEXT NOT NULL,
    definition  TEXT NOT NULL,
    system_id   INTEGER NOT NULL REFERENCES systems(id),
    sign_status TEXT NOT NULL DEFAULT 'sem_video'
                CHECK (sign_status IN ('sem_video', 'provisorio', 'validado')),
    video_url   TEXT,
    CHECK (sign_status = 'sem_video' OR video_url IS NOT NULL)
);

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
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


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

    term_id = {}
    for t in atlas_data.TERMS.values():
        cur = conn.execute(
            "INSERT INTO terms (slug, name_pt, definition, system_id) VALUES (?,?,?,?)",
            (t["slug"], t["name"], t["definition"], sys_id[t["system"]]),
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
