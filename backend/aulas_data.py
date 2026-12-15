"""Conteúdo inicial das videoaulas e dos quizzes (Sprint 4).

Regras do produto:
- Os textos descrevem anatomia em português e se apoiam nos termos do glossário.
- NENHUM sinal em LIBRAS é criado aqui. Os vídeos de aula são de DEMONSTRAÇÃO (cartões com os capítulos, sem
  narração e sem sinais) e a janela de LIBRAS começa vazia ("sem_video") até haver gravação validada.
- O conteúdo precisa ser revisado por docente de Anatomia antes de uso em turmas reais.
"""

READ_CPS = 14  # caracteres por segundo de leitura das legendas (ritmo confortável)
MIN_CHAPTER_S = 10


def chapter_seconds(text):
    """Duração de um capítulo no vídeo de demonstração: o tempo de ler a legenda com calma."""
    return max(MIN_CHAPTER_S, -(-len(text) // READ_CPS))


def chapter_starts(chapters):
    """Segundos de início de cada capítulo, usados no vídeo, nas legendas e na lista de capítulos."""
    starts, t = [], 0
    for _title, text in chapters:
        starts.append(t)
        t += chapter_seconds(text)
    return starts, t

LESSONS = [
    {
        "slug": "esqueleto-axial", "system": "esqueletico", "level": "introdutorio", "minutes": 6,
        "title": "Esqueleto axial: cabeça e tronco",
        "summary": "Os ossos que formam o eixo do corpo: crânio, mandíbula, coluna vertebral, sacro, esterno e costelas.",
        "objectives": [
            "Explicar o que é o esqueleto axial e para que serve.",
            "Nomear os principais ossos da cabeça e da caixa torácica.",
            "Reconhecer a coluna vertebral e o sacro como eixo do tronco.",
            "Localizar esses ossos no atlas 3D.",
        ],
        "chapters": [
            ("O que é o esqueleto axial",
             "O esqueleto axial forma o eixo do corpo. Ele inclui os ossos da cabeça, a coluna vertebral e a caixa torácica. "
             "Sua função é sustentar o corpo e proteger órgãos como o encéfalo, a medula espinal, o coração e os pulmões."),
            ("Crânio e mandíbula",
             "O crânio é o conjunto de ossos da cabeça. Ele protege o encéfalo e forma o esqueleto da face. "
             "A mandíbula é o osso do maxilar inferior e tem a maior mobilidade entre os ossos da face, o que permite mastigar e falar."),
            ("Coluna vertebral e sacro",
             "A coluna vertebral é o eixo ósseo do tronco, formado por vértebras empilhadas. Ela sustenta o peso do corpo e protege a medula espinal. "
             "Na base da coluna fica o sacro, um osso triangular formado pela fusão de cinco vértebras."),
            ("Caixa torácica",
             "O esterno é um osso plano no centro da parte anterior do tórax. As costelas são ossos curvos que se articulam com a coluna vertebral e, "
             "na maior parte, se ligam ao esterno por cartilagens. Juntos, esses ossos formam a caixa torácica, que protege o coração e os pulmões."),
        ],
        "terms": ["cranio", "mandibula", "coluna-vertebral", "sacro", "esterno", "costelas"],
        "quiz": {
            "slug": "esqueleto-axial-quiz", "title": "Quiz: esqueleto axial",
            "description": "Seis perguntas sobre os ossos da cabeça e do tronco. Sem limite de tempo; você pode refazer quando quiser.",
            "questions": [
                ("unica", "Qual osso protege o encéfalo?",
                 [("Crânio", 1), ("Mandíbula", 0), ("Esterno", 0), ("Sacro", 0)],
                 "O crânio é o conjunto de ossos da cabeça: protege o encéfalo e forma o esqueleto da face.", "cranio"),
                ("verdadeiro_falso", "O sacro é formado pela fusão de cinco vértebras.", True,
                 "Verdadeiro. O sacro é um osso triangular que resulta da fusão de cinco vértebras sacrais.", "sacro"),
                ("unica", "Qual osso forma o maxilar inferior?",
                 [("Mandíbula", 1), ("Clavícula", 0), ("Esterno", 0), ("Crânio", 0)],
                 "A mandíbula é o osso do maxilar inferior e a parte móvel da face.", "mandibula"),
                ("multipla", "Quais destes ossos fazem parte da caixa torácica? (marque todos os que se aplicam)",
                 [("Esterno", 1), ("Costelas", 1), ("Fêmur", 0), ("Sacro", 0)],
                 "O esterno e as costelas formam a caixa torácica. O fêmur é da coxa e o sacro fica na base da coluna.", "costelas"),
                ("unica", "Qual é uma das funções da coluna vertebral?",
                 [("Sustentar o corpo e proteger a medula espinal", 1), ("Bombear o sangue para o corpo", 0),
                  ("Produzir os movimentos do ombro", 0), ("Digerir os alimentos", 0)],
                 "A coluna vertebral sustenta o peso do corpo e protege a medula espinal.", "coluna-vertebral"),
                ("verdadeiro_falso", "O esqueleto axial inclui os ossos dos braços e das pernas.", False,
                 "Falso. Os ossos dos membros fazem parte do esqueleto apendicular, assunto da próxima aula.", None),
            ],
        },
    },
    {
        "slug": "esqueleto-apendicular", "system": "esqueletico", "level": "introdutorio", "minutes": 8,
        "title": "Esqueleto apendicular: ombro, braço e perna",
        "summary": "Os ossos dos membros e das cinturas que os prendem ao tronco, da clavícula à fíbula.",
        "objectives": [
            "Distinguir esqueleto apendicular e axial.",
            "Nomear os ossos do membro superior e diferenciar rádio e ulna.",
            "Nomear os ossos do membro inferior e diferenciar tíbia e fíbula.",
            "Reconhecer as cinturas peitoral e pélvica.",
        ],
        "chapters": [
            ("Cinturas e membros",
             "O esqueleto apendicular reúne os ossos dos membros e das cinturas que os prendem ao tronco. "
             "A cintura peitoral, formada por clavícula e escápula, liga o membro superior ao tronco. "
             "A cintura pélvica, formada pelos ossos do quadril, liga o membro inferior ao tronco."),
            ("Ombro e braço",
             "A clavícula é um osso longo em forma de S que liga o esterno à escápula. "
             "A escápula é o osso plano e triangular da parte posterior do ombro. O úmero é o osso longo do braço."),
            ("Antebraço",
             "O antebraço tem dois ossos. O rádio fica do lado do polegar e a ulna fica do lado do dedo mínimo. "
             "Os dois ossos juntos permitem girar a palma da mão para cima e para baixo."),
            ("Quadril e coxa",
             "O osso do quadril é um osso largo formado por ílio, ísquio e púbis. Ele se articula com o sacro e com o fêmur. "
             "O fêmur, osso da coxa, é o mais longo e resistente do corpo. A patela fica na frente do joelho."),
            ("Perna",
             "A perna tem dois ossos. A tíbia fica na parte medial e sustenta o peso do corpo. "
             "A fíbula é mais fina e fica na parte lateral."),
        ],
        "terms": ["clavicula", "escapula", "umero", "radio", "ulna", "osso-do-quadril", "femur", "patela", "tibia", "fibula"],
        "quiz": {
            "slug": "esqueleto-apendicular-quiz", "title": "Quiz: esqueleto apendicular",
            "description": "Seis perguntas sobre os ossos do ombro, do braço, da coxa e da perna.",
            "questions": [
                ("unica", "Qual osso do antebraço fica do lado do polegar?",
                 [("Rádio", 1), ("Ulna", 0), ("Úmero", 0), ("Fíbula", 0)],
                 "O rádio fica do lado do polegar; a ulna fica do lado do dedo mínimo.", "radio"),
                ("unica", "Qual é o osso mais longo e resistente do corpo?",
                 [("Fêmur", 1), ("Tíbia", 0), ("Úmero", 0), ("Fíbula", 0)],
                 "O fêmur, osso da coxa, é o mais longo e resistente do corpo.", "femur"),
                ("verdadeiro_falso", "A fíbula é o osso da perna que sustenta a maior parte do peso do corpo.", False,
                 "Falso. Quem sustenta o peso é a tíbia; a fíbula é mais fina e fica na parte lateral da perna.", "tibia"),
                ("multipla", "Quais ossos formam a cintura peitoral? (marque todos os que se aplicam)",
                 [("Clavícula", 1), ("Escápula", 1), ("Úmero", 0), ("Fêmur", 0)],
                 "A cintura peitoral é formada pela clavícula e pela escápula; o úmero é o osso do braço.", "clavicula"),
                ("unica", "Qual é o osso sesamoide situado na frente do joelho?",
                 [("Patela", 1), ("Tíbia", 0), ("Fíbula", 0), ("Sacro", 0)],
                 "A patela é um osso sesamoide situado na frente do joelho.", "patela"),
                ("unica", "Quais três partes formam o osso do quadril?",
                 [("Ílio, ísquio e púbis", 1), ("Fêmur, tíbia e fíbula", 0), ("Rádio, ulna e úmero", 0), ("Sacro, esterno e costelas", 0)],
                 "O osso do quadril é um osso largo da pelve formado por ílio, ísquio e púbis.", "osso-do-quadril"),
            ],
        },
    },
    {
        "slug": "musculos-tronco-ombro", "system": "muscular", "level": "introdutorio", "minutes": 6,
        "title": "Músculos do tronco e do ombro",
        "summary": "O que são músculos esqueléticos e onde ficam o peitoral maior, o deltoide e o reto do abdome.",
        "objectives": [
            "Explicar como os músculos esqueléticos produzem movimento.",
            "Localizar o peitoral maior e o deltoide.",
            "Reconhecer o reto do abdome e uma de suas funções.",
        ],
        "chapters": [
            ("Músculos esqueléticos",
             "Os músculos esqueléticos se prendem aos ossos e produzem os movimentos do corpo. "
             "Eles se contraem sob controle voluntário, ou seja, por decisão da pessoa. Muitos músculos se ligam aos ossos por tendões."),
            ("Peitoral maior",
             "O peitoral maior é um músculo largo, em forma de leque, na parte anterior do tórax. "
             "Ele ajuda a aproximar o braço do corpo e a girá-lo para dentro."),
            ("Deltoide",
             "O deltoide forma o contorno arredondado do ombro. Ele participa de forma importante do movimento de levantar o braço para o lado, "
             "afastando-o do corpo."),
            ("Reto do abdome",
             "O reto do abdome é um músculo em forma de faixa na parede anterior do abdome. "
             "Ele ajuda a dobrar o tronco para a frente e a manter a postura."),
        ],
        "terms": ["peitoral-maior", "deltoide", "reto-do-abdome"],
        "quiz": {
            "slug": "musculos-tronco-ombro-quiz", "title": "Quiz: músculos do tronco e do ombro",
            "description": "Seis perguntas sobre músculos esqueléticos, peitoral maior, deltoide e reto do abdome.",
            "questions": [
                ("unica", "Qual músculo forma o contorno arredondado do ombro?",
                 [("Deltoide", 1), ("Peitoral maior", 0), ("Reto do abdome", 0), ("Gastrocnêmio", 0)],
                 "O deltoide dá ao ombro o seu contorno arredondado.", "deltoide"),
                ("verdadeiro_falso", "Os músculos esqueléticos se contraem sob controle voluntário.", True,
                 "Verdadeiro. A contração dos músculos esqueléticos acontece por decisão da pessoa.", None),
                ("unica", "Em qual região fica o peitoral maior?",
                 [("Parte anterior do tórax", 1), ("Panturrilha", 0), ("Parede anterior do abdome", 0), ("Ombro, na parte posterior", 0)],
                 "O peitoral maior é um músculo largo, em forma de leque, na parte anterior do tórax.", "peitoral-maior"),
                ("multipla", "Quais destes músculos ficam no tronco ou no ombro? (marque todos os que se aplicam)",
                 [("Deltoide", 1), ("Peitoral maior", 1), ("Reto do abdome", 1), ("Gastrocnêmio", 0)],
                 "Deltoide, peitoral maior e reto do abdome ficam no ombro e no tronco. O gastrocnêmio fica na panturrilha.", "reto-do-abdome"),
                ("unica", "O que liga muitos músculos aos ossos?",
                 [("Tendões", 1), ("Vértebras", 0), ("Artérias", 0), ("Costelas", 0)],
                 "Muitos músculos se ligam aos ossos por tendões.", None),
                ("verdadeiro_falso", "O reto do abdome fica na parte posterior do tronco.", False,
                 "Falso. O reto do abdome fica na parede anterior (da frente) do abdome.", "reto-do-abdome"),
            ],
        },
    },
    {
        "slug": "musculos-membros", "system": "muscular", "level": "introdutorio", "minutes": 6,
        "title": "Músculos dos membros",
        "summary": "Como os músculos movem os membros e onde ficam o bíceps braquial, o quadríceps femoral e o gastrocnêmio.",
        "objectives": [
            "Explicar por que os músculos trabalham em pares ou grupos.",
            "Localizar bíceps braquial, quadríceps femoral e gastrocnêmio.",
            "Associar cada músculo a um movimento do dia a dia.",
        ],
        "chapters": [
            ("Como os músculos movem os membros",
             "Quando um músculo se contrai, ele puxa o osso ao qual está preso. "
             "Por isso os músculos trabalham em pares ou em grupos: enquanto um flexiona uma articulação, outro a estende."),
            ("Bíceps braquial",
             "O bíceps braquial é o músculo da face anterior do braço e tem duas cabeças. "
             "Ele flexiona o cotovelo e também ajuda a girar o antebraço."),
            ("Quadríceps femoral",
             "O quadríceps femoral é um grupo de quatro músculos na face anterior da coxa. "
             "Ele estende o joelho, como ao levantar de uma cadeira ou ao chutar uma bola."),
            ("Gastrocnêmio",
             "O gastrocnêmio é o músculo superficial da panturrilha. "
             "Ele ajuda a levantar o calcanhar, como ao ficar na ponta dos pés."),
        ],
        "terms": ["biceps-braquial", "quadriceps-femoral", "gastrocnemio"],
        "quiz": {
            "slug": "musculos-membros-quiz", "title": "Quiz: músculos dos membros",
            "description": "Seis perguntas sobre bíceps braquial, quadríceps femoral e gastrocnêmio.",
            "questions": [
                ("unica", "Quantos músculos formam o quadríceps femoral?",
                 [("Quatro", 1), ("Dois", 0), ("Três", 0), ("Cinco", 0)],
                 "O quadríceps femoral é um grupo de quatro músculos da face anterior da coxa.", "quadriceps-femoral"),
                ("unica", "Qual músculo fica na face anterior do braço e flexiona o cotovelo?",
                 [("Bíceps braquial", 1), ("Deltoide", 0), ("Gastrocnêmio", 0), ("Reto do abdome", 0)],
                 "O bíceps braquial fica na face anterior do braço, tem duas cabeças e flexiona o cotovelo.", "biceps-braquial"),
                ("verdadeiro_falso", "O quadríceps femoral estende o joelho.", True,
                 "Verdadeiro. Ele estende o joelho, como ao levantar de uma cadeira.", "quadriceps-femoral"),
                ("multipla", "Quais destes músculos ficam nos membros inferiores? (marque todos os que se aplicam)",
                 [("Quadríceps femoral", 1), ("Gastrocnêmio", 1), ("Bíceps braquial", 0), ("Peitoral maior", 0)],
                 "O quadríceps está na coxa e o gastrocnêmio, na panturrilha. O bíceps braquial é do braço e o peitoral maior é do tórax.", "gastrocnemio"),
                ("unica", "Qual destes músculos ajuda a levantar o calcanhar?",
                 [("Gastrocnêmio", 1), ("Deltoide", 0), ("Peitoral maior", 0), ("Reto do abdome", 0)],
                 "O gastrocnêmio, músculo superficial da panturrilha, ajuda a levantar o calcanhar.", "gastrocnemio"),
                ("unica", "O que acontece com o osso quando um músculo se contrai?",
                 [("É puxado pelo músculo, o que move a articulação", 1), ("Fica mais curto", 0),
                  ("Deixa de receber sangue", 0), ("Passa a produzir tendões", 0)],
                 "O músculo puxa o osso ao qual está preso e, assim, move a articulação.", None),
            ],
        },
    },
    {
        "slug": "coracao-grandes-vasos", "system": "cardiovascular", "level": "introdutorio", "minutes": 6,
        "title": "Coração e grandes vasos",
        "summary": "O coração, a aorta e as veias cavas: como o sangue sai do coração e volta a ele.",
        "objectives": [
            "Descrever a função do sistema cardiovascular.",
            "Identificar as quatro cavidades do coração.",
            "Diferenciar a aorta das veias cavas.",
        ],
        "chapters": [
            ("O sistema cardiovascular",
             "O sistema cardiovascular é formado pelo coração e pelos vasos sanguíneos. "
             "Ele leva oxigênio e nutrientes às células e retira delas o gás carbônico e outros resíduos."),
            ("Coração",
             "O coração é um órgão muscular oco que bombeia o sangue pelo corpo. "
             "Ele tem quatro cavidades: dois átrios, que recebem o sangue, e dois ventrículos, que o impulsionam."),
            ("Aorta",
             "A aorta é a maior artéria do corpo. Ela sai do ventrículo esquerdo e distribui o sangue rico em oxigênio para os tecidos."),
            ("Veias cavas",
             "As veias cavas levam o sangue de volta ao coração. A veia cava superior traz o sangue da metade superior do corpo. "
             "A veia cava inferior, a maior veia do corpo, traz o sangue da metade inferior. As duas chegam ao átrio direito."),
        ],
        "terms": ["coracao", "aorta", "veia-cava-superior", "veia-cava-inferior"],
        "quiz": {
            "slug": "coracao-grandes-vasos-quiz", "title": "Quiz: coração e grandes vasos",
            "description": "Seis perguntas sobre o coração, a aorta e as veias cavas.",
            "questions": [
                ("unica", "Qual é a maior artéria do corpo?",
                 [("Aorta", 1), ("Veia cava inferior", 0), ("Artéria femoral", 0), ("Veia cava superior", 0)],
                 "A aorta é a maior artéria do corpo.", "aorta"),
                ("verdadeiro_falso", "O coração tem quatro cavidades.", True,
                 "Verdadeiro: dois átrios, que recebem o sangue, e dois ventrículos, que o impulsionam.", "coracao"),
                ("unica", "Para qual cavidade do coração chegam as veias cavas?",
                 [("Átrio direito", 1), ("Átrio esquerdo", 0), ("Ventrículo direito", 0), ("Ventrículo esquerdo", 0)],
                 "As duas veias cavas desembocam no átrio direito.", "veia-cava-superior"),
                ("multipla", "Quais destes são vasos do sistema cardiovascular? (marque todos os que se aplicam)",
                 [("Aorta", 1), ("Veia cava superior", 1), ("Veia cava inferior", 1), ("Esterno", 0)],
                 "Aorta e veias cavas são vasos sanguíneos. O esterno é um osso.", "aorta"),
                ("unica", "Qual vaso traz de volta ao coração o sangue da metade inferior do corpo?",
                 [("Veia cava inferior", 1), ("Veia cava superior", 0), ("Aorta", 0), ("Artéria femoral", 0)],
                 "A veia cava inferior, a maior veia do corpo, recebe o sangue da metade inferior.", "veia-cava-inferior"),
                ("verdadeiro_falso", "A aorta sai do ventrículo esquerdo.", True,
                 "Verdadeiro. A aorta sai do ventrículo esquerdo e distribui sangue rico em oxigênio.", "aorta"),
            ],
        },
    },
    {
        "slug": "circulacao-membros-inferiores", "system": "cardiovascular", "level": "intermediario", "minutes": 6,
        "title": "Circulação nos membros inferiores",
        "summary": "O caminho do sangue da aorta até a coxa: artérias ilíacas comuns, artéria femoral e retorno pela veia cava inferior.",
        "objectives": [
            "Seguir o caminho do sangue da aorta até a coxa.",
            "Reconhecer as artérias ilíacas comuns e a artéria femoral.",
            "Explicar como o sangue dos membros inferiores volta ao coração.",
        ],
        "chapters": [
            ("Do coração às pernas",
             "O sangue sai do coração pela aorta e desce pelo tronco até o abdome. "
             "No abdome, a aorta se divide em dois ramos que seguem para a pelve e para os membros inferiores."),
            ("Artérias ilíacas comuns",
             "As artérias ilíacas comuns se originam da bifurcação da aorta abdominal. "
             "Cada uma segue para um lado do corpo e se divide em ramos que levam sangue à pelve e ao membro inferior."),
            ("Artéria femoral",
             "A artéria femoral é a principal artéria da coxa. "
             "Na região da virilha ela fica perto da pele, e por isso é possível sentir o seu pulso ali."),
            ("O retorno do sangue",
             "O sangue que desceu pelas artérias volta ao coração pelas veias. "
             "As veias dos membros inferiores se reúnem e levam o sangue até a veia cava inferior."),
        ],
        "terms": ["aorta", "arterias-iliacas-comuns", "arteria-femoral", "veia-cava-inferior"],
        "quiz": {
            "slug": "circulacao-membros-inferiores-quiz", "title": "Quiz: circulação nos membros inferiores",
            "description": "Seis perguntas sobre o caminho do sangue da aorta até a coxa e de volta ao coração.",
            "questions": [
                ("unica", "A aorta abdominal se divide em quais artérias?",
                 [("Artérias ilíacas comuns", 1), ("Artérias femorais", 0), ("Veias cavas", 0), ("Artérias da panturrilha", 0)],
                 "As artérias ilíacas comuns se originam da bifurcação da aorta abdominal.", "arterias-iliacas-comuns"),
                ("unica", "Qual é a principal artéria da coxa?",
                 [("Artéria femoral", 1), ("Aorta", 0), ("Veia cava inferior", 0), ("Artérias ilíacas comuns", 0)],
                 "A artéria femoral é a principal artéria da coxa.", "arteria-femoral"),
                ("verdadeiro_falso", "As artérias ilíacas comuns se originam da bifurcação da aorta abdominal.", True,
                 "Verdadeiro. Cada uma segue para um lado do corpo.", "arterias-iliacas-comuns"),
                ("multipla", "Quais destes vasos levam sangue do coração para os membros inferiores? (marque todos os que se aplicam)",
                 [("Aorta", 1), ("Artérias ilíacas comuns", 1), ("Artéria femoral", 1), ("Veia cava inferior", 0)],
                 "O sangue desce pela aorta, pelas ilíacas comuns e pela artéria femoral. A veia cava inferior traz o sangue de volta.", "aorta"),
                ("unica", "Por qual veia o sangue dos membros inferiores chega ao átrio direito do coração?",
                 [("Veia cava inferior", 1), ("Veia cava superior", 0), ("Aorta", 0), ("Artéria femoral", 0)],
                 "As veias dos membros inferiores levam o sangue até a veia cava inferior.", "veia-cava-inferior"),
                ("verdadeiro_falso", "Na região da virilha é possível sentir o pulso da artéria femoral.", True,
                 "Verdadeiro. Ali a artéria femoral fica perto da pele.", "arteria-femoral"),
            ],
        },
    },
]


def transcript(chapters):
    return "\n\n".join(f"{title}\n{text}" for title, text in chapters)
