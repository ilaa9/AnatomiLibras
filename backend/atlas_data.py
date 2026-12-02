"""Dados do atlas anatômico (Sprint 3).

Os modelos são ESQUEMÁTICOS e ORIGINAIS do projeto (gerados proceduralmente a
partir de primitivas geométricas), por isso a licença é CC0-1.0. Eles servem
para demonstrar o fluxo (sistema -> estrutura -> termo -> sinal) e não
substituem um atlas anatômico de referência.

Sistema de coordenadas: y para cima, z para o observador (vista frontal),
x para a direita da tela. O lado DIREITO do paciente fica em x negativo.
Altura total do corpo ~1,75 (unidades arbitrárias, aproximadamente metros).
"""
import math
import re
import unicodedata


def slugify(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


SYSTEMS = [
    ("esqueletico", "Sistema esquelético"),
    ("muscular", "Sistema muscular"),
    ("nervoso", "Sistema nervoso"),
    ("cardiovascular", "Sistema cardiovascular"),
    ("respiratorio", "Sistema respiratório"),
    ("digestorio", "Sistema digestório"),
    ("urinario", "Sistema urinário"),
    ("reprodutor", "Sistema reprodutor"),
]

_LICENSE = dict(
    author="Equipe AnatomiLibras",
    source="Modelo procedural esquemático original (backend/atlas_data.py)",
    license="CC0-1.0",
    license_url="https://creativecommons.org/publicdomain/zero/1.0/deed.pt-br",
)

MODELS = {
    "esqueletico": dict(title="Esqueleto esquemático", **_LICENSE),
    "muscular": dict(title="Músculos esquemáticos", **_LICENSE),
    "cardiovascular": dict(title="Coração e grandes vasos esquemáticos", **_LICENSE),
}

BONE, MUSCLE, HEART, ARTERY, VEIN = "#e9e1cf", "#d9645d", "#d62839", "#ef4444", "#5b9bff"

TERMS = {}
STRUCTURES = []

_SUFFIX = {"m": ("direito", "esquerdo"), "f": ("direita", "esquerda"), "fp": ("direitas", "esquerdas")}


def ell(c, r):
    return {"type": "ellipsoid", "c": c, "r": r}


def tube(pts, r, sub=3):
    return {"type": "tube", "pts": pts, "r": r, "sub": sub}


def _add(system, term_name, definition, description, color, geometry, name=None):
    tslug = slugify(term_name)
    TERMS.setdefault(tslug, dict(slug=tslug, name=term_name, definition=definition, system=system))
    name = name or term_name
    STRUCTURES.append(dict(
        slug=slugify(name), system=system, name=name, term=tslug,
        description=description, color=color, geometry=geometry,
    ))


def single(system, term_name, definition, description, color, geometry):
    _add(system, term_name, definition, description, color, geometry)


def paired(system, term_name, gender, definition, description, color, make):
    """Cria a estrutura do lado direito (x<0) e do esquerdo (x>0)."""
    for suffix, s in zip(_SUFFIX[gender], (-1, 1)):
        _add(system, term_name, definition, description, color, make(s), name=f"{term_name} {suffix}")


def _ribs(s):
    ribs = []
    for i in range(12):
        y0 = 1.43 - i * 0.03
        amax = math.pi if i < 7 else math.pi * (1 - 0.07 * (i - 6))
        w = 0.045 + 0.012 * min(i, 6) - 0.004 * max(0, i - 6)
        pts = []
        for k in range(9):
            a = amax * k / 8
            x = s * (0.02 + w * math.sin(a))
            z = -0.06 + 0.14 * (1 - math.cos(a)) / 2
            y = y0 - 0.035 * (1 - math.cos(a)) / 2
            pts.append([round(x, 4), round(y, 4), round(z, 4)])
        ribs.append(tube(pts, 0.007, sub=2))
    return ribs


# ---------------------------------------------------------------- esquelético
S = "esqueletico"
single(S, "Crânio",
       "Conjunto de ossos da cabeça que protege o encéfalo e forma o esqueleto da face.",
       "O neurocrânio envolve e protege o encéfalo; o viscerocrânio forma a face. "
       "Neste modelo esquemático o crânio aparece como um volume único.",
       BONE, [ell([0, 1.635, -0.005], [0.075, 0.09, 0.09])])
single(S, "Mandíbula",
       "Osso da face que forma o maxilar inferior.",
       "É o único osso móvel do crânio e se articula com o osso temporal na articulação temporomandibular.",
       BONE, [tube([[-0.055, 1.565, 0.03], [-0.04, 1.535, 0.07], [0, 1.525, 0.088],
                    [0.04, 1.535, 0.07], [0.055, 1.565, 0.03]], 0.011)])
single(S, "Coluna vertebral",
       "Eixo ósseo do tronco formado por vértebras empilhadas.",
       "Tem 33 vértebras: 7 cervicais, 12 torácicas, 5 lombares, 5 sacrais (fundidas no sacro) e 4 coccígeas. "
       "Protege a medula espinal e sustenta o tronco. O modelo mostra apenas a curvatura geral.",
       BONE, [tube([[0, 1.53, -0.01], [0, 1.47, -0.035], [0, 1.35, -0.055], [0, 1.25, -0.06],
                    [0, 1.15, -0.05], [0, 1.05, -0.045], [0, 0.97, -0.05]], 0.016)])
single(S, "Esterno",
       "Osso plano no centro da parte anterior do tórax.",
       "Formado por manúbrio, corpo e processo xifoide. Articula-se com as clavículas e com as cartilagens costais.",
       BONE, [ell([0, 1.31, 0.088], [0.02, 0.09, 0.01])])
paired(S, "Costelas", "fp",
       "Ossos curvos que formam a caixa torácica.",
       "São 12 pares. Os 7 primeiros (costelas verdadeiras) ligam-se ao esterno por cartilagem própria; "
       "do 8º ao 10º ligam-se indiretamente; o 11º e o 12º são flutuantes. Protegem coração e pulmões.",
       BONE, _ribs)
paired(S, "Clavícula", "f",
       "Osso longo em forma de S que liga o esterno à escápula.",
       "Une o esqueleto axial ao membro superior, articulando-se com o esterno e com o acrômio da escápula.",
       BONE, lambda s: [tube([[s * 0.02, 1.42, 0.07], [s * 0.09, 1.43, 0.06], [s * 0.17, 1.41, 0.0]], 0.008)])
paired(S, "Escápula", "f",
       "Osso plano e triangular da parte posterior do ombro.",
       "Articula-se com o úmero (articulação do ombro) e com a clavícula; serve de inserção para muitos músculos do ombro.",
       BONE, lambda s: [ell([s * 0.12, 1.33, -0.075], [0.055, 0.08, 0.01])])
paired(S, "Úmero", "m",
       "Osso longo do braço.",
       "Articula-se com a escápula no ombro e com o rádio e a ulna no cotovelo.",
       BONE, lambda s: [tube([[s * 0.18, 1.38, 0.0], [s * 0.195, 1.25, 0.0], [s * 0.205, 1.12, 0.0]],
                             [0.016, 0.012, 0.016])])
paired(S, "Rádio", "m",
       "Osso do antebraço situado do lado do polegar.",
       "Gira em torno da ulna nos movimentos de pronação e supinação do antebraço.",
       BONE, lambda s: [tube([[s * 0.222, 1.10, 0.012], [s * 0.235, 0.98, 0.025], [s * 0.245, 0.86, 0.035]], 0.009)])
paired(S, "Ulna", "f",
       "Osso do antebraço situado do lado do dedo mínimo.",
       "Forma a parte principal da articulação do cotovelo com o úmero, por meio do processo olécrano.",
       BONE, lambda s: [tube([[s * 0.2, 1.10, -0.005], [s * 0.207, 0.98, 0.005], [s * 0.215, 0.86, 0.02]], 0.009)])
paired(S, "Osso do quadril", "m",
       "Osso largo da pelve formado por ílio, ísquio e púbis.",
       "Os dois ossos do quadril, junto com o sacro e o cóccix, formam a pelve. O acetábulo recebe a cabeça do fêmur.",
       BONE, lambda s: [ell([s * 0.10, 0.93, -0.01], [0.07, 0.075, 0.04])])
single(S, "Sacro",
       "Osso triangular formado pela fusão de cinco vértebras sacrais.",
       "Fica entre os dois ossos do quadril e se articula com a quinta vértebra lombar.",
       BONE, [ell([0, 0.89, -0.06], [0.04, 0.06, 0.02])])
paired(S, "Fêmur", "m",
       "Osso da coxa; é o mais longo e resistente do corpo.",
       "Articula-se com o osso do quadril (articulação do quadril) e com a tíbia e a patela (articulação do joelho).",
       BONE, lambda s: [tube([[s * 0.085, 0.88, 0.0], [s * 0.09, 0.69, 0.01], [s * 0.095, 0.50, 0.02]],
                             [0.022, 0.015, 0.022])])
paired(S, "Patela", "f",
       "Osso sesamoide situado na frente do joelho.",
       "Está inserida no tendão do quadríceps femoral e protege a articulação do joelho.",
       BONE, lambda s: [ell([s * 0.095, 0.485, 0.045], [0.022, 0.026, 0.012])])
paired(S, "Tíbia", "f",
       "Osso da perna situado na parte medial; sustenta o peso do corpo.",
       "Articula-se com o fêmur no joelho e com o tálus no tornozelo.",
       BONE, lambda s: [tube([[s * 0.095, 0.46, 0.015], [s * 0.095, 0.27, 0.007], [s * 0.095, 0.07, 0.0]],
                             [0.02, 0.012, 0.014])])
paired(S, "Fíbula", "f",
       "Osso fino da perna situado na parte lateral.",
       "Sustenta pouco peso corporal; serve de inserção muscular e forma a parte lateral do tornozelo.",
       BONE, lambda s: [tube([[s * 0.125, 0.46, 0.0], [s * 0.123, 0.27, -0.005], [s * 0.12, 0.07, -0.01]], 0.008)])

# ------------------------------------------------------------------- muscular
M = "muscular"
paired(M, "Peitoral maior", "m",
       "Músculo largo, em forma de leque, na parte anterior do tórax.",
       "Aduz e gira medialmente o braço. Origina-se na clavícula, no esterno e nas cartilagens costais e se insere no úmero.",
       MUSCLE, lambda s: [ell([s * 0.09, 1.33, 0.095], [0.08, 0.07, 0.02])])
paired(M, "Deltoide", "m",
       "Músculo que forma o contorno arredondado do ombro.",
       "A porção média abduz o braço; a anterior flexiona e a posterior estende. Insere-se na tuberosidade deltóidea do úmero.",
       MUSCLE, lambda s: [ell([s * 0.19, 1.38, 0.0], [0.04, 0.06, 0.04])])
paired(M, "Bíceps braquial", "m",
       "Músculo da face anterior do braço, com duas cabeças.",
       "Flexiona o antebraço no cotovelo e realiza a supinação do antebraço.",
       MUSCLE, lambda s: [tube([[s * 0.19, 1.33, 0.035], [s * 0.2, 1.23, 0.035], [s * 0.21, 1.14, 0.03]],
                               [0.02, 0.03, 0.012])])
paired(M, "Reto do abdome", "m",
       "Músculo em forma de faixa na parede anterior do abdome.",
       "Flexiona o tronco e comprime as vísceras abdominais. É dividido por interseções tendíneas.",
       MUSCLE, lambda s: [tube([[s * 0.03, 1.18, 0.09], [s * 0.03, 1.06, 0.085], [s * 0.03, 0.95, 0.08]], 0.03)])
paired(M, "Quadríceps femoral", "m",
       "Grupo de quatro músculos da face anterior da coxa.",
       "Estende a perna no joelho. Seu tendão envolve a patela e se insere na tíbia.",
       MUSCLE, lambda s: [tube([[s * 0.10, 0.86, 0.04], [s * 0.10, 0.70, 0.05], [s * 0.10, 0.54, 0.05]],
                               [0.045, 0.05, 0.025])])
paired(M, "Gastrocnêmio", "m",
       "Músculo superficial da panturrilha.",
       "Realiza a flexão plantar do pé e auxilia na flexão do joelho. Insere-se no calcâneo pelo tendão do calcâneo.",
       MUSCLE, lambda s: [tube([[s * 0.10, 0.46, -0.03], [s * 0.10, 0.34, -0.03], [s * 0.10, 0.22, -0.02]],
                               [0.035, 0.032, 0.015])])

# ------------------------------------------------------------ cardiovascular
C = "cardiovascular"
single(C, "Coração",
       "Órgão muscular oco que bombeia o sangue pelo corpo.",
       "Tem quatro câmaras: dois átrios e dois ventrículos. Fica no mediastino, com o ápice voltado para a esquerda.",
       HEART, [ell([0.03, 1.26, 0.04], [0.055, 0.07, 0.05])])
single(C, "Aorta",
       "Maior artéria do corpo.",
       "Sai do ventrículo esquerdo, forma o arco da aorta e desce à esquerda da linha mediana, "
       "distribuindo sangue oxigenado para o corpo.",
       ARTERY, [tube([[0.0, 1.30, 0.04], [0.0, 1.40, 0.03], [0.03, 1.44, 0.0], [0.05, 1.40, -0.03],
                      [0.04, 1.20, -0.04], [0.025, 1.0, -0.03]], 0.014)])
single(C, "Veia cava superior",
       "Veia calibrosa que leva ao coração o sangue da metade superior do corpo.",
       "Recebe o sangue da cabeça, do pescoço, dos membros superiores e da parte superior do tronco e o conduz ao átrio direito.",
       VEIN, [tube([[-0.025, 1.41, 0.02], [-0.027, 1.34, 0.03], [-0.025, 1.29, 0.035]], 0.012)])
single(C, "Veia cava inferior",
       "Maior veia do corpo.",
       "Recebe o sangue dos membros inferiores e do abdome e o conduz ao átrio direito.",
       VEIN, [tube([[-0.03, 1.22, 0.02], [-0.035, 1.10, 0.0], [-0.035, 0.98, -0.02]], 0.014)])
single(C, "Artérias ilíacas comuns",
       "Artérias originadas da bifurcação da aorta abdominal.",
       "Irrigam a pelve e os membros inferiores. Cada uma se divide em artéria ilíaca interna e externa.",
       ARTERY, [tube([[0.02, 0.99, -0.02], [-0.03, 0.94, -0.005], [-0.08, 0.88, 0.02]], 0.01),
                tube([[0.02, 0.99, -0.02], [0.05, 0.94, -0.005], [0.08, 0.88, 0.02]], 0.01)])
paired(C, "Artéria femoral", "f",
       "Principal artéria da coxa.",
       "Continua a artéria ilíaca externa abaixo do ligamento inguinal e irriga o membro inferior.",
       ARTERY, lambda s: [tube([[s * 0.08, 0.88, 0.03], [s * 0.085, 0.72, 0.035], [s * 0.09, 0.55, 0.03]], 0.009)])
