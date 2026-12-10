"""Motor de Séries Longas Contínuas (6 a 10+ partes) de Sobrevivência no Apocalipse em estilo Lego (Canal 4)."""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path

from src.channels import get_channel
from src.config import GEMINI_API_KEY, GEMINI_MODEL, SERIES_DIR, STORIES_DIR
from src.story_adapter import AdaptedScript, SceneSpec


@dataclass
class SeriesState:
    series_id: str
    series_title: str
    apocalypse_type: str  # "zumbi", "biblico", "alienigena", "fim_da_vida"
    planned_parts: int
    last_completed_part: int
    current_day: int
    protagonist_lego: str
    current_location: str
    inventory: list[str]
    last_cliffhanger: str
    history: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SeriesState":
        return cls(**data)


# Bíblias narrativas de 8 episódios interligados por subtema (funcionam 100% offline e sem chave de API!)
SERIES_BIBLES: dict[str, dict] = {
    "zumbi": {
        "series_id": "serie_zumbi_zona_morta",
        "series_title": "DIÁRIO DA ZONA MORTA",
        "protagonist_lego": (
            "a gritty survivor yellow LEGO minifigure with messy dark hair, stubble, "
            "an olive-green tactical LEGO jacket, and a brown plastic LEGO backpack"
        ),
        "initial_location": "Apartamento no 12º andar em São Paulo",
        "initial_inventory": ["Lanterna de pilha", "Garrafa d'água pela metade", "Pé de cabra vermelho"],
        "episodes": [
            {
                "day": 1,
                "hook": "Dia 1 do Apocalipse Zumbi: trancado no décimo segundo andar sem comida!",
                "location": "Prédio isolado no centro",
                "scenes": [
                    (
                        "Tudo desmoronou em quarenta e oito horas. As sirenes pararam de tocar hoje cedo e lá embaixo a avenida inteira virou um mar de infectados.",
                        "looking down from a high 12th-floor LEGO apartment balcony at a ruined city street crowded with shambling zombie LEGO minifigures below",
                    ),
                    (
                        "Minha água acaba amanhã e a energia do prédio cortou de vez. Colei fita isolante na porta pra abafar qualquer barulho dos meus passos.",
                        "taping a heavy LEGO apartment door shut in dim emergency lighting, holding a half-empty translucent blue LEGO water bottle",
                    ),
                    (
                        "Pelo rádio de pilha, captei uma transmissão repetindo que o último helicóptero de resgate pousa no Hospital Central daqui a cinco dias!",
                        "crouching beside a flickering vintage LEGO radio unit on a wooden table with tense dramatic rim lighting",
                    ),
                    (
                        "Peguei meu pé de cabra, coloquei o básico na mochila e abri devagar a porta da escada de emergência no escuro absoluto.",
                        "opening a heavy metal LEGO stairwell door holding a red LEGO crowbar and shining a tiny flashlight down dark brick stairs",
                    ),
                    (
                        "Quando cheguei no sétimo andar, congelei: a porta corta-fogo estava arrancada e dezenas de olhos brilhavam no corredor escuro!",
                        "terrifying view of a wrecked dark LEGO hallway where zombie LEGO minifigures with pale greenish faces slowly turn toward the light",
                    ),
                    (
                        "Um deles pisou em cacos de vidro e todos olharam direto pra mim! Segue o perfil agora porque a Parte 2 já vai sair!",
                        "close-up of shocked survivor LEGO minifigure holding a red crowbar backing away up LEGO stairs as shadows rush closer",
                    ),
                ],
                "cliffhanger": "Cercado na escada de emergência do 7º andar por infectados que ouviram barulho.",
            },
            {
                "day": 1,
                "hook": "Parte 2 • Cercado no sétimo andar no meio do Apocalipse Zumbi!",
                "location": "Garagem subterrânea do prédio",
                "scenes": [
                    (
                        "No sétimo andar, os infectados dispararam escada acima! Não dava tempo de voltar pro décimo segundo, então pulei pelo duto de lixo lateral!",
                        "leaping toward a metal LEGO trash chute hatch in a dark stairwell while zombie LEGO figures lunge from below",
                    ),
                    (
                        "Despenquei direto numa caçamba de sacos plásticos na garagem subterrânea. Meu braço ralou feio, mas pelo menos amorteceu a queda.",
                        "climbing out of a green LEGO dumpster inside a dark underground LEGO parking garage filled with dusty abandoned LEGO cars",
                    ),
                    (
                        "A garagem estava num breu gelado, iluminada só pela seta piscando de uma caminhonete abandonada perto do portão de ferro.",
                        "abandoned LEGO pickup truck with glowing amber hazard lights blinking inside a misty dark brick-built underground garage",
                    ),
                    (
                        "Corri agachado até a caminhonete: a chave ainda estava no contato, mas o portão automático da garagem estava travado na corrente!",
                        "peering inside a dusty LEGO pickup truck cabin seeing tiny LEGO keys dangling in the ignition",
                    ),
                    (
                        "Quando forcei o cadeado do portão com o pé de cabra, o estalo do ferro ecoou pela garagem inteira... e os carros começaram a balançar!",
                        "straining to break a heavy grey LEGO chain on a garage gate with a red LEGO crowbar as shadowy figures rise between parked cars",
                    ),
                    (
                        "A corrente arrebentou, mas algo agarrou minha mochila por trás no escuro! Segue pra não perder a Parte 3!",
                        "dramatic horror shot of a pale zombie LEGO claw hand grabbing the brown LEGO backpack of the terrified survivor",
                    ),
                ],
                "cliffhanger": "Algo agarrou a mochila dele no escuro da garagem justo quando o portão abriu.",
            },
            {
                "day": 2,
                "hook": "Parte 3 • Soltei a mochila pra sobreviver, mas perdi todos os meus suprimentos!",
                "location": "Farmácia saqueada a 4 quadras do prédio",
                "inventory": ["Pé de cabra vermelho", "Gaze e antibiótico", "2 garrafas d'água"],
                "scenes": [
                    (
                        "Soltei as alças da mochila no reflexo e rolei por baixo do portão de ferro segundos antes da horda bater nas grades!",
                        "sliding underneath a half-open metal LEGO garage gate onto a wet ruined city street while zombie hands reach through the bars",
                    ),
                    (
                        "Saí vivo na rua vazia sob chuva fina, mas minha água e meu rádio ficaram presos lá dentro da garagem na mochila!",
                        "standing breathless in rain on a ruined LEGO street holding only a red LEGO crowbar, looking back at the locked garage",
                    ),
                    (
                        "Com sede e febre do corte no braço, avistei uma farmácia de esquina com a grade meio torta e entrei sem fazer um pio.",
                        "sneaking into a ransacked LEGO pharmacy store with broken shelves and scattered tiny LEGO medicine bottles",
                    ),
                    (
                        "Atrás do balcão revirado achei gaze, antibiótico e duas garrafas d'água intactas... até ouvir o engatilhar seco de algo nas minhas costas!",
                        "kneeling behind a white LEGO pharmacy counter holding a blue water bottle while freezing in fear",
                    ),
                    (
                        "Virei devagar: outra sobrevivente de jaqueta amarela apontava um sinalizador pra mim, protegendo um garotinho escondido atrás da prateleira.",
                        "female survivor yellow LEGO minifigure in a weathered yellow raincoat aiming a red flare tool while shielding a small LEGO child",
                    ),
                    (
                        "Antes que eu levantasse as mãos, um caminhão desgovernado explodiu no poste lá fora atraindo a rua inteira! Parte 4 no perfil!",
                        "fiery orange explosion glow illuminating the shattered front window of the LEGO pharmacy as both survivors look outside in shock",
                    ),
                ],
                "cliffhanger": "Um caminhão bateu lá fora atraindo dezenas de infectados para a farmácia onde ele encontrou outros dois sobreviventes.",
            },
            {
                "day": 2,
                "hook": "Parte 4 • Três sobreviventes cercados numa farmácia em chamas!",
                "location": "Túneis do metrô abandonado",
                "inventory": ["Pé de cabra vermelho", "2 garrafas d'água", "Mapa do metrô (Helena)", "Sinalizador (Helena)"],
                "scenes": [
                    (
                        "Com a rua inteira tomada pelo fogo e pelos infectados correndo pro barulho, eu gritei pra mulher: 'Ou a gente foge junto agora, ou ninguém sai daqui!'",
                        "tense alliance inside a smoky LEGO pharmacy as the male survivor in olive jacket helps the woman in yellow raincoat lift a metal grate",
                    ),
                    (
                        "Ela abaixou o sinalizador e apontou pro alçapão de manutenção nos fundos que ligava na galeria pluvial até a estação do metrô.",
                        "climbing down a rusty LEGO ladder through a floor hatch into a dark brick-built maintenance tunnel",
                    ),
                    (
                        "Descemos pro túnel do metrô e trancamos a escotilha de ferro bem na hora em que ouvimos a vitrine da farmácia estilhaçar lá em cima!",
                        "locking an overhead metal LEGO hatch from inside a dark brick subway tunnel as dust falls from above",
                    ),
                    (
                        "Ela se apresentou como Helena e disse que tinha o mapa das linhas subterrâneas direto até o quarteirão do Hospital Central.",
                        "huddling around a small glowing lantern on LEGO subway tracks studying a printed LEGO map tile together",
                    ),
                    (
                        "Caminhamos pelos trilhos por uma hora, até a lanterna iluminar uma barricada militar abandonada cheia de caixas lacradas... e nenhum soldado.",
                        "eerie abandoned military LEGO barricade across dark subway tracks with green LEGO supply crates and hazard stripes",
                    ),
                    (
                        "Quando abrimos a primeira caixa, descobrimos por que o exército fugiu daquele túnel! Segue agora pra ver a Parte 5!",
                        "shocked faces lit by cold green glow coming from inside an opened military LEGO crate in the dark subway tunnel",
                    ),
                ],
                "cliffhanger": "Encontraram uma barricada militar abandonada no metrô com algo assustador dentro das caixas e nos trilhos à frente.",
            },
            {
                "day": 3,
                "hook": "Parte 5 • O que o exército escondeu nos túneis do metrô?!",
                "location": "Plataforma interditada da Estação Sé",
                "scenes": [
                    (
                        "Dentro da caixa militar não tinha munição: havia máscaras de gás e um aviso escrito à mão dizendo 'NÃO RESPIREM OS ESPOROS DO TÚNEL NORTE!'",
                        "holding up a black LEGO gas mask piece and a warning clipboard beside green military LEGO crates on dark subway tracks",
                    ),
                    (
                        "Vestimos as três máscaras na mesma hora! Cem metros à frente, as paredes do metrô estavam cobertas por raízes cinzentas pulsando no escuro.",
                        "three LEGO survivors wearing gas masks walking cautiously past creepy glowing grey organic LEGO vines covering tunnel walls",
                    ),
                    (
                        "No meio dos vagões tombados, dezenas de infectados estavam parados como estátuas, reagindo apenas a vibrações no chão!",
                        "silent frozen zombie LEGO figures standing motionless inside a derailed LEGO subway train car covered in mist",
                    ),
                    (
                        "Passamos pisando de leve dormente por dormente... até o pé do garotinho esbarrar numa lata vazia que rolou pelos trilhos fazendo eco!",
                        "tiny silver LEGO tin can rolling across dark LEGO train tracks in extreme macro close-up",
                    ),
                    (
                        "Todas as estátuas abriram os olhos ao mesmo tempo! Helena disparou o sinalizador pro fundo do túnel pra atrair eles pro lado oposto!",
                        "bright red flare sparking down a dark LEGO tunnel distracting dozens of waking zombie LEGO figures",
                    ),
                    (
                        "Subimos a escada rolante quebrada rumo à superfície, mas a saída estava soldada por fora! Parte 6 já vai pro ar, segue aí!",
                        "pounding desperately on heavy steel LEGO plates welded across a subway exit gate while red flare light fades behind them",
                    ),
                ],
                "cliffhanger": "Presos no topo da escada do metrô com a grade soldada por fora enquanto o sinalizador apaga lá embaixo.",
            },
            {
                "day": 4,
                "hook": "Parte 6 • A saída do metrô estava soldada por fora com a horda subindo!",
                "location": "Telhados próximos ao Hospital Central",
                "scenes": [
                    (
                        "A grade principal estava soldada, mas vi uma janela de ventilação lateral enferrujada! Encaixei o pé de cabra e forcei até os parafusos estourarem!",
                        "prying open a rusted side ventilation grate made of LEGO bricks near the ceiling of a subway exit",
                    ),
                    (
                        "Empurrei o garoto e a Helena pra fora e passei por último bem quando as mãos alcançaram meus coturnos! Caímos num beco ao pôr do sol.",
                        "pulling himself out onto a sunset-lit ruined LEGO alleyway just in time, slamming a heavy LEGO dumpster over the vent",
                    ),
                    (
                        "Subimos pela escada de incêndio até o topo de um prédio comercial. De lá de cima, finalmente vimos o heliporto do Hospital Central a duas quadras!",
                        "three LEGO survivors standing on a LEGO rooftop at golden-red sunset looking across ruined brick buildings toward a hospital helipad",
                    ),
                    (
                        "Só tinha um problema gigante: a ponte até o hospital estava partida ao meio e um grupo armado bloqueava a única passarela!",
                        "looking through tiny LEGO binoculars at hostile masked LEGO scavengers guarding a makeshift bridge between buildings",
                    ),
                    (
                        "Faltavam menos de vinte e quatro horas pro último helicóptero pousar, e a fumaça preta no horizonte mostrava que a cidade ia ser bombardeada!",
                        "dark smoke columns rising on the horizon behind a LEGO city skyline under ominous twilight clouds",
                    ),
                    (
                        "À meia-noite bolamos o plano mais arriscado das nossas vidas pra atravessar aquela ponte! Segue pra ver a Parte 7!",
                        "drawing a daring plan with chalk on dusty LEGO rooftop tiles under moonlight",
                    ),
                ],
                "cliffhanger": "Precisam atravessar a passarela vigiada por saqueadores antes do último helicóptero e do bombardeio final.",
            },
            {
                "day": 5,
                "hook": "Parte 7 • Últimas horas antes da cidade inteira ser apagada do mapa!",
                "location": "Ala superior do Hospital Central",
                "scenes": [
                    (
                        "Às quatro da manhã, empurramos um gerador velho ladeira abaixo na rua vizinha. O barulho atraiu tanto os infectados quanto os guardas da ponte!",
                        "sparks flying as an old yellow LEGO generator rolls down a sloped LEGO street creating a loud diversion at night",
                    ),
                    (
                        "Aproveitamos a confusão na rua e cruzamos por uma tábua estreita estendida entre as sacadas do terceiro andar no escuro!",
                        "balancing carefully across a narrow wooden LEGO plank high above a dark street between two ruined LEGO balconies",
                    ),
                    (
                        "A tábua rachou quando passei por último! Fiquei pendurado pela mão na beirada da janela do hospital até a Helena me puxar pra dentro!",
                        "hanging by one yellow plastic LEGO claw hand from a broken hospital window ledge while Helena grabs his wrist",
                    ),
                    (
                        "Corremos pelos corredores escuros do Hospital Central subindo rumo ao heliporto enquanto o som das hélices do helicóptero já cortava as nuvens!",
                        "sprinting up a damaged LEGO hospital staircase as bright searchlight beams sweep through shattered windows",
                    ),
                    (
                        "Chegamos na porta do terraço... mas um infectado colossal bloqueava o corredor final entre nós e a escada do heliporto!",
                        "massive armored hulk-like zombie LEGO figure blocking the double doors to the hospital rooftop helipad",
                    ),
                    (
                        "A porta do helicóptero já estava fechando lá fora! A Parte 8 é o Grande Final dessa temporada — segue pra não perder!",
                        "dramatic split tension shot of spinning LEGO helicopter blades on the roof in heavy rain waiting to take off",
                    ),
                ],
                "cliffhanger": "O helicóptero está decolando no terraço e um infectado gigante bloqueia a última porta.",
            },
            {
                "day": 5,
                "hook": "Parte 8 (Final da Temporada 1) • O último helicóptero está decolando sem nós!",
                "location": "Heliporto do Hospital Central",
                "scenes": [
                    (
                        "Não dava pra vencer aquela criatura na força! Vi um cilindro de oxigênio caído no corredor e rolei ele direto pros pés do monstro!",
                        "rolling a red pressurized LEGO oxygen tank across a wet hospital floor toward a giant zombie LEGO figure",
                    ),
                    (
                        "Destravei a válvula com uma paulada do pé de cabra! O cilindro saiu rasgando o corredor como um torpedo e derrubou o monstro pela janela!",
                        "dramatic action shot of a pressurized LEGO cylinder blasting forward knocking the zombie figure through glass",
                    ),
                    (
                        "Arrombamos a porta do terraço debaixo do temporal! O helicóptero já estava a dois metros do chão começando a subir!",
                        "bursting onto a rain-soaked LEGO rooftop helipad under blinding searchlights as a rescue LEGO helicopter lifts off",
                    ),
                    (
                        "Ergui o garoto e a Helena até os soldados puxarem os dois pra dentro, e saltei agarrando o trem de pouso no último segundo!",
                        "leaping through rain to grab the landing skid of a rising LEGO rescue helicopter above the ruined LEGO city",
                    ),
                    (
                        "Lá de cima das nuvens, vimos os caças cruzarem o céu e transformarem a cidade inteira em cinzas... achando que estávamos salvos.",
                        "looking out an open LEGO helicopter doorway at distant bright flashes across the dark LEGO city below",
                    ),
                    (
                        "Até o piloto olhar no radar em choque e dizer: 'A base da ilha parou de responder!' Querem a Temporada 2? Comenta 'PARTE 9' aqui!",
                        "shocked LEGO helicopter pilot pointing at a glowing red warning radar screen inside the cockpit",
                    ),
                ],
                "cliffhanger": "Escaparam no helicóptero, mas o radar mostra que a ilha segura de destino caiu em silêncio total.",
            },
        ],
    },
    "biblico": {
        "series_id": "serie_biblico_trombetas",
        "series_title": "DEPOIS DAS TROMBETAS",
        "protagonist_lego": (
            "a stunned young male yellow LEGO minifigure wearing a dark navy LEGO coat "
            "and carrying a weathered leather-brown LEGO satchel"
        ),
        "initial_location": "Rodovia parada ao entardecer",
        "initial_inventory": ["Lanterna", "Caderno de anotações", "Rádio AM"],
        "episodes": [
            {
                "day": 1,
                "hook": "Parte 1 • Três toques ecoaram no céu e metade da cidade desapareceu!",
                "location": "Avenida central silenciosa",
                "scenes": [
                    (
                        "Às quinze pras seis da tarde, um som parecido com trombetas metálicas gigantes fez todos os vidros da cidade vibrarem ao mesmo tempo.",
                        "hundreds of yellow LEGO minifigures stopping on a busy LEGO city street looking up at dramatic golden-red parting storm clouds",
                    ),
                    (
                        "Um clarão branco durou um único piscar de olhos. Quando voltei a enxergar, metade dos motoristas tinha sumido deixando apenas roupas vazias nos bancos!",
                        "eerie highway built of LEGO bricks filled with stopped driverless LEGO cars with doors open under a blood-red twilight sky",
                    ),
                    (
                        "Aviões sem piloto caíam longe no horizonte e todos os celulares mostravam apenas estática e um contador regressivo estranho.",
                        "looking at a tiny glowing LEGO phone screen showing static while smoke rises behind distant LEGO skyscrapers",
                    ),
                    (
                        "Corri até a casa da minha família: a porta estava trancada por dentro, o jantar ainda fervia no fogão... mas não havia ninguém lá.",
                        "empty warm LEGO kitchen with a pot steaming on the stove and nobody inside, eerie shafts of red sunset light",
                    ),
                    (
                        "Quando a primeira noite caiu, o céu não tinha nenhuma estrela — e sombras altas demais começaram a caminhar pelas ruas apagadas!",
                        "peeking through LEGO window blinds at towering shadowy winged silhouettes moving down a pitch-black street",
                    ),
                    (
                        "Uma batida lenta soou na minha porta e uma voz idêntica à minha pediu pra entrar! Segue agora pra assistir a Parte 2!",
                        "terrified yellow LEGO minifigure in navy coat staring at the front LEGO door as red light seeps beneath the crack",
                    ),
                ],
                "cliffhanger": "Algo lá fora imitou a própria voz dele batendo na porta na primeira noite de escuridão.",
            },
        ],
    },
    "alienigena": {
        "series_id": "serie_alien_ceu_silencioso",
        "series_title": "CÉU SILENCIOSO",
        "protagonist_lego": (
            "a resourceful yellow LEGO minifigure engineer wearing a grey hooded LEGO parka "
            "and noise-dampening headphones around his neck"
        ),
        "initial_location": "Subsolo de uma oficina mecânica",
        "initial_inventory": ["Medidor de decibéis", "Chave inglesa", "Sinalizadores químicos"],
        "episodes": [
            {
                "day": 1,
                "hook": "Parte 1 • As naves desceram das nuvens e caçam qualquer som acima de um sussurro!",
                "location": "Oficina mecânica às escuras",
                "scenes": [
                    (
                        "Elas não mandaram aviso nem tentaram contato. Três estruturas negras do tamanho de montanhas pararam sobre as capitais ao amanhecer.",
                        "colossal monolithic black triangular alien craft hovering silently in low fog above a miniature LEGO city skyline",
                    ),
                    (
                        "Em dez minutos aprendemos a nova lei da Terra: qualquer barulho mais alto que um sussurro atrai os coletores mecânicos em segundos!",
                        "sleek spider-like metallic alien drone built from black and cyan LEGO pieces scanning a silent ruined street with a blue laser",
                    ),
                    (
                        "Me escondi no fosso de uma oficina mecânica descalço, usando apenas meias grossas pra não fazer barulho nos ladrilhos.",
                        "yellow LEGO minifigure in grey parka crouching silently inside a dark LEGO auto repair pit holding breath",
                    ),
                    (
                        "Montei um medidor caseiro de LED no pulso: luz verde significa seguro; se bater no vermelho, você tem três segundos pra sumir.",
                        "macro close-up of a yellow LEGO wrist holding a tiny glowing green LED meter brick in a dark workshop",
                    ),
                    (
                        "Pela fresta da oficina, vi um feixe azul escanear os prédios vizinhos procurando sobreviventes pelo calor e pelo som.",
                        "blinding cyan alien spotlight beam slicing through dusty LEGO garage windows in thick fog",
                    ),
                    (
                        "Foi quando o telefone fixo antigo na parede da oficina começou a tocar no volume máximo! Segue pra ver a Parte 2!",
                        "old red wall-mounted LEGO telephone ringing on a brick wall while the wrist meter flashes bright red",
                    ),
                ],
                "cliffhanger": "Um telefone antigo na parede da oficina tocou alto atraindo os coletores alienígenas.",
            },
        ],
    },
    "fim_da_vida": {
        "series_id": "serie_gelo_sol_apagou",
        "series_title": "QUANDO O SOL APAGOU",
        "protagonist_lego": (
            "a bundled-up yellow LEGO minifigure survivor wearing a heavy orange arctic LEGO winter coat "
            "and snow goggles pushed up on forehead"
        ),
        "initial_location": "Estação meteorológica congelada",
        "initial_inventory": ["Lanterna térmica", "Mapa do Bunker Geotérmico", "Ração militar"],
        "episodes": [
            {
                "day": 1,
                "hook": "Parte 1 • O Sol perdeu o brilho há sete dias e os oceanos já estão congelando!",
                "location": "Cidade coberta por três metros de neve",
                "scenes": [
                    (
                        "Ninguém sabe explicar o que atingiu o Sol, mas em uma semana o meio-dia virou meia-noite e a temperatura caiu pra quarenta graus negativos!",
                        "dim dying dark-red sun barely glowing in a black sky above a frozen snow-covered city built entirely from white and icy-blue LEGO bricks",
                    ),
                    (
                        "A rede elétrica mundial colapsou ontem. Sem aquecimento, qualquer casa comum vira um túmulo de gelo em poucas horas.",
                        "frost-covered LEGO living room with icicles hanging from LEGO furniture and frozen windows",
                    ),
                    (
                        "Antes da internet cair de vez, vazou a coordenada de um complexo geotérmico subterrâneo construído perto de uma fenda vulcânica.",
                        "survivor LEGO minifigure in heavy orange arctic coat studying a glowing digital map tablet inside a candlelit tent",
                    ),
                    (
                        "Vesti três camadas térmicas, liguei meu aquecedor portátil a gás e saí caminhando por cima dos telhados soterrados pela nevasca.",
                        "walking across snow-buried LEGO rooftops at the level of traffic lights during a howling blizzard with glowing lantern",
                    ),
                    (
                        "A superfície da Terra ficou tão silenciosa que dá pra ouvir o próprio ar estalando de frio a cada passo na neve.",
                        "wide cinematic shot of a lone orange-coated LEGO minifigure trekking across a vast frozen LEGO highway full of iced-over cars",
                    ),
                    (
                        "De repente, o gelo debaixo dos meus pés trincou... e vi luzes acesas embaixo da avenida congelada! Segue pra ver a Parte 2!",
                        "looking down through cracked translucent blue LEGO ice bricks into a mysteriously lit underground chamber below",
                    ),
                ],
                "cliffhanger": "O gelo trincou revelando uma estrutura iluminada misteriosa embaixo da avenida congelada.",
            },
        ],
    },
}


def _state_path(series_id: str) -> Path:
    return SERIES_DIR / f"{series_id}.json"


def list_active_series() -> list[SeriesState]:
    states: list[SeriesState] = []
    for p in sorted(SERIES_DIR.glob("*.json")):
        try:
            states.append(SeriesState.from_dict(json.loads(p.read_text(encoding="utf-8"))))
        except Exception:
            pass
    return states


def _init_or_load_series(apocalypse_type: str, planned_parts: int = 8) -> SeriesState:
    if apocalypse_type not in SERIES_BIBLES:
        apocalypse_type = "zumbi"
    bible = SERIES_BIBLES[apocalypse_type]
    sp = _state_path(bible["series_id"])
    if sp.exists():
        return SeriesState.from_dict(json.loads(sp.read_text(encoding="utf-8")))

    state = SeriesState(
        series_id=bible["series_id"],
        series_title=bible["series_title"],
        apocalypse_type=apocalypse_type,
        planned_parts=max(6, planned_parts),
        last_completed_part=0,
        current_day=1,
        protagonist_lego=bible["protagonist_lego"],
        current_location=bible["initial_location"],
        inventory=list(bible["initial_inventory"]),
        last_cliffhanger="Início do colapso global.",
        history=[],
    )
    sp.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return state


def _generate_continuation_with_gemini(state: SeriesState, next_part: int) -> dict:
    """Gera automaticamente novos episódios (ex: Partes 2..12+) mantendo continuidade total da série!"""
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    is_finale = next_part == state.planned_parts

    history_text = "\n".join(
        f"- Parte {h['part']} (Dia {h['day']}): {h['cliffhanger']}"
        for h in state.history[-5:]
    ) or "Primeiro episódio."

    prompt = f"""
Você é o showrunner de uma série viral de Sobrevivência no Apocalipse estilo LEGO 3D para TikTok/Shorts/Reels.
Série: {state.series_title} (Subtema: {state.apocalypse_type})
Episódio atual a escrever: PARTE {next_part} (Meta da temporada: {state.planned_parts} partes)
Dia atual de sobrevivência: Dia {state.current_day}
Local atual: {state.current_location}
Inventário atual: {", ".join(state.inventory)}
Protagonista LEGO (fixo): {state.protagonist_lego}
Histórico recente:
{history_text}
GANCHO EXATO DO EPISÓDIO ANTERIOR (resolva isso logo na Cena 1!):
{state.last_cliffhanger}

Regras:
1. Comece a Cena 1 resolvendo imediatamente a tensão deixada no gancho anterior!
2. Escreva exatamente 6 cenas em primeira pessoa em PT-BR (total de 150 a 180 palavras para ~58s de vídeo).
3. {"Como é o FINAL DE TEMPORADA, entregue um clímax épico e deixe uma pergunta pros seguidores pedirem a próxima temporada!" if is_finale else f"Termine a Cena 6 em um NOVO CLIFFHANGER eletrizante convidando a seguir o perfil para ver a Parte {next_part + 1}!"}

Retorne APENAS JSON válido:
{{
  "day": {state.current_day + 1},
  "hook": "Parte {next_part} • Frase curta e tensa em PT-BR (máx 13 palavras)",
  "new_location": "Novo local ao fim do episódio",
  "new_inventory": ["item 1", "item 2"],
  "scenes": [
    {{
      "narration": "Fala em PT-BR (20 a 28 palavras)",
      "scene_en": "Ação e cenário em INGLÊS com minifiguras e blocos LEGO (sem repetir o style suffix)"
    }}
  ],
  "cliffhanger": "Resumo de 1 frase do gancho final deixado para a Parte {next_part + 1}"
}}
"""
    resp = _call_gemini_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75),
        model=_cfg.GEMINI_MODEL,
        api_key=_cfg.GEMINI_API_KEY,
    )
    return json.loads(resp.text)


def _generate_procedural_continuation(state: SeriesState, next_part: int) -> dict:
    """Fallback local sem API key caso a série passe dos episódios pré-escritos da bíblia."""
    day = state.current_day + 1
    return {
        "day": day,
        "hook": f"Parte {next_part} • Dia {day} sobrevivendo quando tudo parecia perdido!",
        "new_location": f"Setor Subterrâneo {next_part}",
        "new_inventory": state.inventory,
        "scenes": [
            {
                "narration": f"Depois do susto de ontem em {state.current_location}, mal consegui fechar os olhos antes de precisar correr de novo ao amanhecer!",
                "scene_en": "running cautiously through ruined LEGO corridors holding a flashlight in dramatic morning dust",
            },
            {
                "narration": "Os suprimentos estão no limite e cada rua parece mais perigosa do que no dia anterior.",
                "scene_en": "checking nearly empty LEGO backpack supplies behind a crumbling brick wall",
            },
            {
                "narration": "Encontrei marcas recentes de outros sobreviventes pintadas num muro indicando um abrigo fortificado logo adiante.",
                "scene_en": "shining a light on mysterious yellow survival symbols painted on grey LEGO bricks",
            },
            {
                "narration": "Segui as marcas pelo quarteirão silencioso, tomando cuidado com cada esquina destruída pelo caminho.",
                "scene_en": "sneaking past overturned LEGO vehicles in a misty abandoned street",
            },
            {
                "narration": "Quando finalmente avistei os portões de ferro do abrigo, percebi luzes vermelhas piscando lá dentro!",
                "scene_en": "approaching massive fortified LEGO steel gates with eerie red emergency lights flashing",
            },
            {
                "narration": f"A escotilha abriu sozinha na minha frente revelando algo inacreditável! Segue agora pra não perder a Parte {next_part + 1}!",
                "scene_en": "standing shocked before an opening underground LEGO bunker hatch emitting bright golden light",
            },
        ],
        "cliffhanger": "A escotilha do abrigo misterioso se abriu sozinha revelando luz intensa lá dentro.",
    }


_CURATED_APOCALYPSE_SHOTS: dict[tuple[str, int], list[dict]] = {
    ("zumbi", 1): [
        {"shot": "apoc_z01_balcony_ruins"},
        {"shot": "apoc_z02_door_tape_water"},
        {"shot": "apoc_z03_radio_broadcast"},
        {"shot": "apoc_z04_stairwell_12f"},
        {"shot": "apoc_z05_breach_7f", "time_label": "DESCIDA  •  7º ANDAR"},
        {"shot": "apoc_z06_glass_ambush_cliff"},
    ],
    ("zumbi", 2): [
        {"shot": "apoc_z07_trash_chute_leap"},
        {"shot": "apoc_z08_dumpster_landing", "time_label": "SUBSOLO G2  •  GARAGEM"},
        {"shot": "apoc_z09_blinking_pickup"},
        {"shot": "apoc_z10_keys_and_chain"},
        {"shot": "apoc_z11_crowbar_snap_echo"},
        {"shot": "apoc_z12_backpack_grab_cliff"},
    ],
    ("zumbi", 3): [
        {"shot": "apoc_z13_drop_pack_gate_roll"},
        {"shot": "apoc_z14_rain_street_no_supplies"},
        {"shot": "apoc_z15_pharmacy_sneak_entry"},
        {"shot": "apoc_z16_counter_loot_click"},
        {"shot": "apoc_z17_helena_flare_standoff"},
        {"shot": "apoc_z18_truck_explosion_cliff"},
    ],
    ("zumbi", 4): [
        {"shot": "apoc_z19_pharmacy_fire_alliance"},
        {"shot": "apoc_z20_hatch_ladder_descent"},
        {"shot": "apoc_z21_subway_hatch_lock"},
        {"shot": "apoc_z22_helena_subway_map"},
        {"shot": "apoc_z23_abandoned_military_barricade"},
        {"shot": "apoc_z24_military_crate_cliff"},
    ],
}


def generate_next_apocalypse_episode(
    apocalypse_type: str = "zumbi",
    planned_parts: int = 8,
    target_part: int | None = None,
) -> AdaptedScript:
    """Gera o próximo episódio sequencial da série escolhida e salva o progresso em data/series/."""
    profile = get_channel("apocalipse")
    state = _init_or_load_series(apocalypse_type, planned_parts=planned_parts)
    next_part = target_part if target_part is not None else (state.last_completed_part + 1)

    bible_eps = SERIES_BIBLES[state.apocalypse_type]["episodes"]

    ep_data: dict
    if next_part <= len(bible_eps):
        raw_ep = bible_eps[next_part - 1]
        ep_data = {
            "day": raw_ep["day"],
            "hook": raw_ep["hook"],
            "new_location": raw_ep["location"],
            "new_inventory": raw_ep.get("inventory", state.inventory),
            "scenes": [
                {"narration": nar, "scene_en": sen}
                for nar, sen in raw_ep["scenes"]
            ],
            "cliffhanger": raw_ep["cliffhanger"],
        }
    elif GEMINI_API_KEY:
        ep_data = _generate_continuation_with_gemini(state, next_part)
    else:
        ep_data = _generate_procedural_continuation(state, next_part)

    curated_shots = _CURATED_APOCALYPSE_SHOTS.get((state.apocalypse_type, next_part), [])
    scenes: list[SceneSpec] = []
    for idx, s in enumerate(ep_data["scenes"], start=1):
        full_prompt = f"{state.protagonist_lego}, {s['scene_en']}, {profile.lego_style_suffix}"
        shot_cfg = dict(curated_shots[idx - 1]) if idx <= len(curated_shots) else None
        scenes.append(SceneSpec(index=idx, narration=s["narration"], lego_prompt=full_prompt, shot_config=shot_cfg))

    ep_id = f"{state.series_id}_pt{next_part:02d}"
    header_badge = f"{state.series_title} • PARTE {next_part}"
    day_author = f"Dia {ep_data['day']:02d}"

    script = AdaptedScript(
        story_id=ep_id,
        subreddit=header_badge,
        author=day_author,
        upvotes_display=f"Pt.{next_part}",
        comments_display=f"Dia {ep_data['day']}",
        hook_title_pt=ep_data["hook"],
        protagonist_lego=state.protagonist_lego,
        scenes=scenes,
        youtube_title=f"{state.series_title} - Parte {next_part} 🧱☢️"[:65],
        caption_text=(
            f"{ep_data['hook']}\n\n"
            f"📺 Série: {state.series_title} (Parte {next_part})\n"
            f"O que você faria no Dia {ep_data['day']}? Segue {profile.handle} pra não perder a Parte {next_part + 1}! 👇"
        ),
        hashtags=profile.default_hashtags + [f"#parte{next_part}"],
    )

    # Atualiza e persiste o estado vivo da série!
    state.last_completed_part = max(state.last_completed_part, next_part)
    state.current_day = int(ep_data["day"])
    state.current_location = ep_data["new_location"]
    state.inventory = ep_data.get("new_inventory", state.inventory)
    state.last_cliffhanger = ep_data["cliffhanger"]
    state.history = [h for h in state.history if h.get("part") != next_part]
    state.history.append(
        {
            "part": next_part,
            "day": state.current_day,
            "location": state.current_location,
            "cliffhanger": state.last_cliffhanger,
        }
    )
    _state_path(state.series_id).write_text(
        json.dumps(state.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    out_script = STORIES_DIR / f"script_apocalipse_{ep_id}.json"
    out_script.write_text(json.dumps(script.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return script
