"""Comandos de administração da plataforma (quem opera o servidor).

  python -m backend.manage instituicao "Nome da instituição"
  python -m backend.manage admin --instituicao 1 --nome "Nome" --email a@b.br      (a senha é pedida no terminal)
  python -m backend.manage senha --email a@b.br                                 (gera link de redefinição para quem perdeu o acesso)
  python -m backend.manage demo                                                    (dados FICTÍCIOS, só para testes locais)
"""
import argparse
import getpass
import os
import sys

from . import aulas, contas, db as dbm, demo


def main(argv=None):
    ap = argparse.ArgumentParser(prog="backend.manage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("instituicao")
    a.add_argument("nome")
    b = sub.add_parser("admin")
    b.add_argument("--instituicao", type=int, required=True)
    b.add_argument("--nome", required=True)
    b.add_argument("--email", required=True)
    c = sub.add_parser("senha")
    c.add_argument("--email", required=True)
    sub.add_parser("demo")
    args = ap.parse_args(argv)
    conn = dbm.connect(os.environ.get("ANATOMILIBRAS_DB", "anatomilibras.db"))
    dbm.init_db(conn)
    dbm.seed(conn)
    aulas.seed_aulas(conn)
    stamp = contas.iso(contas.now())
    if args.cmd == "instituicao":
        code = contas.new_code("INST")
        cur = conn.execute("INSERT INTO institutions (name, code, created_at) VALUES (?,?,?)", (args.nome, code, stamp))
        conn.commit()
        print(f"Instituição {cur.lastrowid} criada. Código de cadastro: {code}")
    elif args.cmd == "admin":
        password = os.environ.get("ANATOMILIBRAS_NOVA_SENHA") or getpass.getpass("Senha (mín. 8 caracteres): ")
        if len(password) < 8:
            sys.exit("A senha deve ter ao menos 8 caracteres.")
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role, institution_id, consent_at, created_at) VALUES (?,?,?,?,?,?,?)",
            (args.nome, args.email.lower(), contas.hash_password(password), "administrador", args.instituicao, stamp, stamp))
        conn.commit()
        print("Administrador criado.")
    elif args.cmd == "senha":
        u = conn.execute("SELECT id FROM users WHERE email = ?", (args.email.lower(),)).fetchone()
        if u is None:
            sys.exit("Usuário não encontrado.")
        token = contas.issue_reset_token(conn, u["id"])
        print(f"Link de redefinição (vale {contas.RESET_HOURS} h, uso único): entrar.html#/redefinir/{token}")
        print("Entregue à pessoa pelo endereço do site, por exemplo https://SEU-SITE/entrar.html#/redefinir/...")
    else:
        if conn.execute("SELECT 1 FROM institutions WHERE code = 'INST-DEMO22'").fetchone():
            sys.exit("Os dados de demonstração já existem neste banco.")
        demo.build_demo(conn)
        print(f"Dados FICTÍCIOS criados. Logins: admin@demo.invalid, professor@demo.invalid, estudante@demo.invalid (senha: {demo.DEMO_PASSWORD}).")
        print("Não use em produção.")


if __name__ == "__main__":
    main()
