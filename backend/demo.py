"""Dados FICTÍCIOS de demonstração para os painéis (Sprint 5).

Nunca são criados automaticamente. Servem para (1) testes, (2) a versão estática publicada no GitHub Pages
e (3) uso local: python -m backend.manage demo. Nomes, e-mails e resultados são inventados.
"""
import random
from datetime import datetime, timedelta, timezone

from . import contas

DEMO_PASSWORD = "demonstracao-123"
INSTITUTION = "Instituição de demonstração (dados fictícios)"
NAMES = ["Ana Demo", "Bruno Demo", "Carla Demo", "Davi Demo", "Elisa Demo", "Fábio Demo", "Gisele Demo",
         "Hugo Demo", "Iara Demo", "João Demo", "Karen Demo", "Lucas Demo"]
# tema -> (nome da atividade, facilidade média 0..1)
ACTIVITIES = {
    "esqueletico": ("Quiz: ossos do corpo (demonstração)", 0.82),
    "muscular": ("Quiz: músculos (demonstração)", 0.66),
    "cardiovascular": ("Quiz: coração e vasos (demonstração)", 0.48),
}


def build_demo(conn, now=None, seed=42):
    """Cria instituição, turmas, professor, administrador, 12 estudantes, acessos e resultados fictícios."""
    now = now or datetime.now(timezone.utc)
    rng = random.Random(seed)
    stamp = contas.iso(now)
    pw = contas.hash_password(DEMO_PASSWORD)
    inst = conn.execute("INSERT INTO institutions (name, code, created_at) VALUES (?,?,?)", (INSTITUTION, "INST-DEMO22", stamp)).lastrowid

    def user(name, email, role, class_id=None):
        return conn.execute(
            "INSERT INTO users (name, email, password_hash, role, institution_id, class_id, consent_at, created_at, last_login) VALUES (?,?,?,?,?,?,?,?,?)",
            (name, email, pw, role, inst, class_id, stamp, stamp, stamp)).lastrowid

    admin = user("Administradora Demo", "admin@demo.invalid", "administrador")
    teacher = user("Professor Demo", "professor@demo.invalid", "professor")
    turma_a = conn.execute("INSERT INTO classes (institution_id, name, code, teacher_id, created_at) VALUES (?,?,?,?,?)",
                           (inst, "Anatomia I — Turma A (demonstração)", "TURMA-DEMO22", teacher, stamp)).lastrowid
    conn.execute("INSERT INTO classes (institution_id, name, code, teacher_id, created_at) VALUES (?,?,?,?,?)",
                 (inst, "Anatomia I — Turma B (demonstração)", "TURMA-DEMO33", None, stamp))
    terms = [r["slug"] for r in conn.execute("SELECT slug FROM terms ORDER BY id")]
    structs = [r["slug"] for r in conn.execute("SELECT slug FROM structures ORDER BY id")]
    ids = []
    for i, name in enumerate(NAMES):
        email = "estudante@demo.invalid" if i == 0 else f"estudante{i + 1}@demo.invalid"
        uid = user(name, email, "estudante", turma_a)
        ids.append(uid)
        engagement = 0.3 + 0.7 * rng.random()
        for _ in range(int(40 * engagement)):
            at = now - timedelta(days=rng.random() * 14, hours=rng.random() * 10)
            kind, pool = ("termo", terms) if rng.random() < 0.6 else ("estrutura", structs)
            conn.execute("INSERT INTO events (user_id, kind, ref, at) VALUES (?,?,?,?)", (uid, kind, rng.choice(pool), contas.iso(at)))
        skill = 0.75 + 0.5 * rng.random()
        for theme, (activity, ease) in ACTIVITIES.items():
            for k in range(rng.randint(1, 3)):
                top = 10
                score = max(0, min(top, round(top * min(1, ease * skill) + rng.randint(-1, 1))))
                at = now - timedelta(days=rng.random() * 12)
                conn.execute("INSERT INTO results (user_id, activity, theme, score, max_score, at) VALUES (?,?,?,?,?,?)",
                             (uid, activity, theme, score, top, contas.iso(at)))
    conn.execute("INSERT INTO feedback (institution_id, kind, message, contact, created_at) VALUES (?,?,?,?,?)",
                 (inst, "sugestao", "Mensagem de demonstração: seria bom ter mais sinais do sistema muscular.", None, stamp))
    conn.execute("INSERT INTO feedback (institution_id, kind, message, status, reply, created_at, answered_at) VALUES (?,?,?,?,?,?,?)",
                 (inst, "duvida", "Mensagem de demonstração: como entro na minha turma?", "respondido",
                  "Use o código da turma na tela de cadastro.", stamp, stamp))
    conn.commit()
    return {"instituicao": inst, "admin": admin, "professor": teacher, "turma": turma_a, "estudantes": ids}
