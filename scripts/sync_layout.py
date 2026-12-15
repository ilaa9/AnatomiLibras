"""Mantém o cabeçalho, o rodapé e o <head> comuns iguais em todas as páginas (Sprint 1).

Uso:  python scripts/sync_layout.py
Cada página marca as áreas compartilhadas com <!-- layout:topo -->…<!-- /layout:topo -->
e <!-- layout:rodape -->…<!-- /layout:rodape -->. O item atual do menu recebe aria-current="page".
"""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "backend" / "static"
VERSION = "0.8.3"
MENU = [("index.html", "Início"), ("atlas.html", "Atlas 3D"), ("glossario.html", "Glossário"), ("aulas.html", "Videoaulas"),
        ("quizzes.html", "Quizzes"), ("suporte.html", "Suporte")]
CONTA = ("entrar.html", "painel.html")
PAGES = ["index.html", "atlas.html", "glossario.html", "aulas.html", "quizzes.html", "conteudo.html", "suporte.html", "entrar.html", "painel.html", "admin.html", "privacidade.html"]


def topo(page):
    itens = []
    for href, nome in MENU:
        cur = ' aria-current="page"' if href == page else ""
        itens.append(f'        <li><a href="{href}"{cur}>{nome}</a></li>')
    cur = ' aria-current="page"' if page in CONTA else ""
    itens.append(f'        <li><a href="entrar.html" id="nav-conta" class="menu-conta"{cur}>Entrar</a></li>')
    return f'''<!-- layout:topo -->
  <header class="topo">
    <a class="marca" href="index.html"><img src="static/img/logo.svg" alt="" width="40" height="40"><span>AnatomiLibras</span></a>
    <nav aria-label="Principal">
      <ul class="menu">
{chr(10).join(itens)}
      </ul>
    </nav>
  </header>
  <!-- /layout:topo -->'''


RODAPE = '''<!-- layout:rodape -->
  <footer class="rodape">
    <div class="rodape-grade">
      <div>
        <p class="rodape-marca">AnatomiLibras</p>
        <p>Anatomia Humana e LIBRAS, com acessibilidade desde o início. Projeto em desenvolvimento: os sinais só aparecem depois de validados por pessoas surdas e especialistas.</p>
      </div>
      <nav aria-label="Rodapé">
        <ul class="rodape-links">
          <li><a href="privacidade.html">Privacidade (LGPD)</a></li>
          <li><a href="suporte.html">Suporte e tutoriais</a></li>
          <li><a href="admin.html">Gestão do glossário (equipe)</a></li>
          <li><a href="conteudo.html">Gestão de aulas e quizzes (professores)</a></li>
          <li><a href="https://github.com/ilaa9/AnatomiLibras" rel="noopener">Código no GitHub</a></li>
        </ul>
      </nav>
      <p class="rodape-creditos">Modelos 3D esquemáticos próprios (CC0-1.0). Fontes Nunito e Fredoka, licença SIL OFL 1.1.</p>
    </div>
  </footer>
  <!-- /layout:rodape -->'''


def sync(page):
    path = STATIC / page
    html = path.read_text(encoding="utf-8")
    # <head>: ícone e folha de estilo com versão (evita cache antigo)
    html = re.sub(r'<link rel="icon"[^>]*>', '<link rel="icon" href="static/img/favicon.svg" type="image/svg+xml">', html)
    html = re.sub(r'<link rel="stylesheet" href="static/css/style\.css[^"]*">', f'<link rel="stylesheet" href="static/css/style.css?v={VERSION}">', html)
    html = re.sub(r'(src="static/js/[a-z]+\.js)\?v=[0-9.]+"', rf'\1?v={VERSION}"', html)
    if "<!-- layout:topo -->" in html:
        html = re.sub(r"<!-- layout:topo -->.*?<!-- /layout:topo -->", lambda m: topo(page), html, flags=re.S)
    else:
        html = re.sub(r'<header class="topo">.*?</header>', lambda m: topo(page), html, count=1, flags=re.S)
    if "<!-- layout:rodape -->" in html:
        html = re.sub(r"<!-- layout:rodape -->.*?<!-- /layout:rodape -->", lambda m: RODAPE, html, flags=re.S)
    else:
        html = html.replace("</main>\n", "</main>\n\n  " + RODAPE + "\n", 1)
    path.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    for p in PAGES:
        if (STATIC / p).exists():
            sync(p)
            print("ok", p)
