"""Catálogo e gerador de Lendas Brasileiras e Urbanas em estilo Lego Sombrio (Canal 3)."""

from __future__ import annotations

import json
import re
from src.channels import get_channel
from src.config import GEMINI_API_KEY, GEMINI_MODEL, SEEN_LEGENDS_FILE, STORIES_DIR
from src.story_adapter import AdaptedScript, SceneSpec


BUILTIN_LEGENDS: list[dict] = [
    {
        "id": "lenda_setealem",
        "region": "São Paulo, SP (1994)",
        "category_header": "ARQUIVO URBANO • SETEALÉM",
        "hook_title_pt": "Peguei o ônibus errado e fui parar em Setealém!",
        "protagonist_lego": "a young male yellow LEGO minifigure wearing a 1990s denim LEGO jacket and carrying a backpack",
        "scenes": [
            (
                "Em uma noite fria em São Paulo, entrei no meu ônibus de sempre sem perceber que todos os passageiros estavam em silêncio absoluto e com rostos pálidos.",
                "sitting inside an old vintage Brazilian city bus built from glossy LEGO bricks at night, surrounded by eerie pale silent LEGO minifigure passengers staring forward",
            ),
            (
                "Quando olhei pela janela, as avenidas tinham sumido. O ônibus cruzava uma estrada coberta de neblina densa sob um céu roxo escuro que não existia no mapa.",
                "looking out a LEGO bus window in shock at a mysterious foggy street with twisted dark LEGO buildings under an eerie purple night sky",
            ),
            (
                "Tentei perguntar ao cobrador onde estávamos, mas uma senhora segurou meu braço gelado e sussurrou: 'Você não deveria estar aqui! Desça agora para Setealém não te prender!'",
                "an elderly LEGO minifigure grabbing the arm of a shocked young male yellow LEGO minifigure in a denim jacket inside a dimly lit LEGO bus",
            ),
            (
                "O motorista abriu a porta no meio de um bairro antigo e vazio. Assim que pisei na calçada, figuras sombrias começaram a sair dos becos olhando fixamente pra mim.",
                "stepping off a LEGO bus onto a misty cobblestone LEGO street while creepy shadowy LEGO figures emerge from dark brick alleyways",
            ),
            (
                "Corri desesperado até avistar um clarão amarelo no fim da rua. Atravessei a neblina de olhos fechados ouvindo passos rápidos logo atrás das minhas costas!",
                "running in panic down a foggy dark LEGO street toward a distant warm yellow streetlamp light while dark shadows stretch behind",
            ),
            (
                "De repente, acordei caído num ponto de ônibus comum, mas meu relógio estava parado às três e sete. Você acredita que Setealém realmente existe?",
                "waking up sitting on a wet LEGO bus stop bench checking a tiny LEGO wristwatch in disbelief under flickering streetlamp light",
            ),
        ],
    },
    {
        "id": "lenda_corpo_seco",
        "region": "Interior de Minas Gerais",
        "category_header": "FOLCLORE SOMBRIO • MINAS GERAIS",
        "hook_title_pt": "Por que nem a terra aceitou enterrar o Corpo-Seco?",
        "protagonist_lego": "a frightened Brazilian truck driver yellow LEGO minifigure wearing a plaid flannel LEGO shirt and cap",
        "scenes": [
            (
                "No interior de Minas, todo caminhoneiro conhece a regra: nunca pare o caminhão perto de uma árvore seca isolada na beira da estrada de madrugada.",
                "a Brazilian truck built of LEGO bricks parked on a lonely red-dirt LEGO road at night beside a twisted dead leafless LEGO tree",
            ),
            (
                "Reza a lenda que ali vive o Corpo-Seco: um homem tão cruel em vida que, quando morreu, nem o céu, nem o inferno e nem a própria terra aceitaram seus ossos!",
                "an eerie ancient graveyard built of LEGO bricks at night with disturbed earth and creepy green mist rising under a full moon",
            ),
            (
                "Numa entrega atrasada, o pneu do meu caminhão estourou bem em frente a um tronco retorcido. Desci com a lanterna tremendo no silêncio total da mata.",
                "a yellow LEGO minifigure truck driver in a plaid shirt shining a tiny LEGO flashlight at a flat LEGO truck tire on a dark misty road",
            ),
            (
                "Foi quando ouvi estalos secos vindo de cima dos galhos, como peças velhas se mexendo sozinhas no escuro logo acima da minha cabeça!",
                "low-angle shot looking up at twisted dark LEGO tree branches at night where two glowing eerie eyes peer down through the mist",
            ),
            (
                "Uma figura ressecada e pálida tentou pular sobre a cabine! Pulei pro volante, bati a porta no último segundo e acelerei até com o pneu estourado!",
                "terrified LEGO truck driver slamming the red LEGO truck door shut as a creepy withered shadowy LEGO creature reaches from the dark",
            ),
            (
                "No dia seguinte, havia marcas fundas de garras na lataria do caminhão. Você teria coragem de dirigir sozinho por essa estrada à noite?",
                "examining deep scratch marks on the side of a LEGO truck cabin at dawn with wide shocked eyes",
            ),
        ],
    },
    {
        "id": "lenda_et_varginha",
        "region": "Varginha, MG (Janeiro de 1996)",
        "category_header": "CASO REAL OU LENDA? • VARGINHA",
        "hook_title_pt": "O que realmente aconteceu no terreno baldio de Varginha em 1996?",
        "protagonist_lego": "three startled young Brazilian yellow LEGO minifigures standing together on a rainy afternoon",
        "scenes": [
            (
                "Em vinte de janeiro de mil novecentos e noventa e seis, três jovens cortavam caminho por um terreno baldio em Varginha quando sentiram um cheiro forte de enxofre.",
                "three young yellow LEGO minifigures walking past a weathered brick wall next to an overgrown LEGO vacant lot under stormy grey skies",
            ),
            (
                "Agachada junto ao muro branco, havia uma criatura marrom de pele brilhante, três calombos na cabeça e olhos enormes vermelhos que pareciam pedir socorro!",
                "mysterious crouching reddish-brown LEGO alien creature with three head ridges and large glowing red eyes beside a white LEGO brick wall",
            ),
            (
                "Elas saíram correndo apavoradas! Poucas horas depois, caminhões do exército e viaturas cercaram quarteirões inteiros da cidade debaixo de chuva forte.",
                "olive-green military LEGO trucks and LEGO soldiers cordoning off a rainy Brazilian town street built entirely of LEGO bricks",
            ),
            (
                "Moradores juram ter visto médicos e militares entrando escondidos na ala isolada do hospital local durante a madrugada, proibindo qualquer visita.",
                "secretive night scene outside a LEGO hospital entrance with flashing red-and-blue lights and uniformed LEGO figures carrying a covered crate",
            ),
            (
                "A versão oficial disse que tudo não passou de confusão na tempestade, mas testemunhas até hoje mantêm cada palavra do que viram naquele muro.",
                "close-up of a serious yellow LEGO minifigure witness speaking into microphones in front of a board of mysterious LEGO photos",
            ),
            (
                "Mais de trinta anos depois, o mistério continua sem resposta. Pra você, o Caso Varginha foi real ou invenção?",
                "mysterious glowing UFO beam shining over a miniature LEGO Brazilian town at night, dramatic cinematic lighting",
            ),
        ],
    },
    {
        "id": "lenda_pisadeira",
        "region": "Interior de SP e MG",
        "category_header": "TERROR NOTURNO • A PISADEIRA",
        "hook_title_pt": "Acordou sem conseguir se mexer? Cuidado com a Pisadeira!",
        "protagonist_lego": "a terrified yellow LEGO minifigure lying awake in a cozy wooden LEGO bed at night",
        "scenes": [
            (
                "Os antigos do interior sempre avisavam: nunca vá dormir de barriga cheia olhando para o teto, porque alguém fica escutando lá de cima das telhas.",
                "moonlit Brazilian country house roof built out of terracotta-orange LEGO tiles with eerie shadows creeping across the roof",
            ),
            (
                "Às três da manhã, abri os olhos no escuro do quarto. Eu estava cem por cento acordado, mas nenhum músculo do meu corpo obedecia!",
                "close-up of a wide-eyed yellow LEGO minifigure lying flat under a LEGO blanket in a dark bedroom lit by cold blue moonlight",
            ),
            (
                "No forro de madeira do telhado, comecei a ouvir passos lentos e pesados estalando cada telha, descendo devagar em direção à minha cama.",
                "creepy shadowy clawed LEGO silhouette emerging from the dark wooden ceiling rafters of a LEGO bedroom",
            ),
            (
                "Um peso gelado esmagou meu peito tirando todo o meu ar, enquanto uma risada rouca ecoava no canto escuro do quarto sem que eu conseguisse gritar!",
                "dramatic horror lighting on a paralyzed yellow LEGO minifigure in bed with dark mist pressing down on the blanket",
            ),
            (
                "Reuni todas as minhas forças só para mexer a ponta de um dedo. No mesmo instante, a sombra sumiu pela fresta do telhado como fumaça!",
                "yellow LEGO minifigure gasping and sitting upright in bed as a trail of dark smoke vanishes through the LEGO window",
            ),
            (
                "A ciência chama de paralisia do sono... mas o folclore brasileiro dá outro nome há séculos. Você já sentiu isso de madrugada?",
                "frightened yellow LEGO minifigure sitting on the edge of the bed holding a lamp, staring up at the dark ceiling rafters",
            ),
        ],
    },
    {
        "id": "lenda_loira_banheiro",
        "region": "Guaratinguetá, SP",
        "category_header": "LENDA ESCOLAR • A HISTÓRIA REAL",
        "hook_title_pt": "A história real e triste por trás da Loira do Banheiro!",
        "protagonist_lego": "a curious Brazilian student yellow LEGO minifigure in a white school shirt carrying a LEGO notebook",
        "scenes": [
            (
                "Quase todo brasileiro já teve medo de entrar sozinho no banheiro da escola, mas pouca gente sabe que essa lenda nasceu de uma mulher real do século dezenove!",
                "spooky empty Brazilian school bathroom built from glossy white and blue LEGO tiles with flickering fluorescent ceiling light",
            ),
            (
                "Em Guaratinguetá, vivia Maria Augusta de Oliveira, uma jovem loira de família rica que fugiu para Paris para escapar de um casamento forçado infeliz.",
                "19th-century blonde female yellow LEGO minifigure in an elegant vintage LEGO dress looking out a mansion window built of bricks",
            ),
            (
                "Aos vinte e seis anos, ela morreu misteriosamente em um navio voltando ao Brasil, e seu corpo ficou exposto numa urna de vidro no casarão da família!",
                "old historic Brazilian mansion built entirely of LEGO bricks under stormy night clouds with warm candlelit windows",
            ),
            (
                "Anos depois, em mil novecentos e dois, aquele exato casarão virou uma escola pública. E depois de um incêndio misterioso, os relatos começaram nos corredores!",
                "vintage Brazilian school corridor built of LEGO bricks at night with eerie mist drifting out from beneath a bathroom door",
            ),
            (
                "Alunos diziam ouvir torneiras abrindo sozinhas e ver o reflexo de uma jovem loira pálida no espelho pedindo apenas um copo d'água antes de sumir.",
                "frightened student LEGO minifigure staring into a glossy LEGO bathroom mirror where a ghostly blonde LEGO reflection appears",
            ),
            (
                "Na sua época de escola, você tinha coragem de olhar no espelho do banheiro vazio ou saía correndo?",
                "student LEGO minifigure running out of a dark LEGO school hallway looking back in panic",
            ),
        ],
    },
    {
        "id": "lenda_procissao_almas",
        "region": "Ouro Preto, MG",
        "category_header": "MISTÉRIO HISTÓRICO • OURO PRETO",
        "hook_title_pt": "Se ouvir cânticos na rua de madrugada, NÃO entregue nada pela janela!",
        "protagonist_lego": "an elderly curious yellow LEGO minifigure resident wearing pajamas peering out a wooden LEGO window",
        "scenes": [
            (
                "Nas ladeiras de pedra de Ouro Preto, moradores mais velhos trancam todas as janelas de madeira antes da meia-noite quando a neblina desce da serra.",
                "steep colonial cobblestone street in Ouro Preto Brazil built entirely from LEGO bricks covered in thick midnight fog",
            ),
            (
                "Conta a lenda que uma moradora fofoqueira ouviu cânticos baixos na rua deserta e abriu uma fresta da janela para espiar quem passava lá fora.",
                "yellow LEGO minifigure opening a colonial blue wooden LEGO shutter at night to peek down at the misty street",
            ),
            (
                "Uma fila silenciosa de figuras encapuzadas subia a ladeira carregando grandes velas acesas que não derretiam mesmo debaixo do vento frio!",
                "eerie procession of hooded LEGO figures walking up a foggy cobblestone LEGO street holding glowing yellow LEGO candles",
            ),
            (
                "Uma das figuras parou embaixo da janela dela, estendeu uma vela apagada e pediu para ela guardar até a noite seguinte.",
                "hooded LEGO figure beneath a colonial window handing a long white LEGO candle up to a nervous yellow LEGO minifigure",
            ),
            (
                "Quando o sol nasceu, a mulher abriu o armário e gelou: no lugar da cera branca da vela, havia um osso antigo gelado em cima da mesa!",
                "shocked yellow LEGO minifigure gasping in morning light looking at a white LEGO bone piece resting inside an open wooden LEGO cabinet",
            ),
            (
                "Naquela noite ela precisou devolver o objeto na janela para quebrar a maldição. Você espiaria a rua às três da manhã?",
                "dark foggy colonial LEGO street at midnight with a single glowing lantern in the distance",
            ),
        ],
    },
]


def _load_seen_legends() -> set[str]:
    if not SEEN_LEGENDS_FILE.exists():
        return set()
    try:
        return set(json.loads(SEEN_LEGENDS_FILE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def _mark_legend_seen(legend_id: str) -> None:
    seen = _load_seen_legends()
    seen.add(legend_id)
    SEEN_LEGENDS_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def _generate_legend_with_gemini(topic: str) -> AdaptedScript:
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    profile = get_channel("lendas")
    prompt = f"""
Crie um roteiro curto viral de terror/mistério sobre a seguinte Lenda Brasileira / Lenda Urbana do Brasil:
Tema: {topic}

Retorne APENAS JSON válido no formato:
{{
  "region": "Cidade/Região e época (ex: Interior do Pará)",
  "category_header": "ARQUIVO SOMBRIO • LENDAS DO BRASIL",
  "hook_title_pt": "Título intrigante e assustador em PT-BR (máx 14 palavras)",
  "protagonist_lego": "Descrição física em INGLÊS da minifigura LEGO protagonista",
  "scenes": [
    {{
      "index": 1,
      "narration": "Narração em PT-BR (20 a 28 palavras, ritmo envolvente)",
      "lego_prompt": "Cena em INGLÊS mostrando minifiguras e cenários brasileiros construídos em peças LEGO"
    }}
  ],
  "youtube_title": "Título curto para Shorts (máx 62 caracteres)",
  "caption_text": "Pergunta engajadora sobre a lenda ({profile.handle})"
}}
Crie exatamente 6 cenas em "scenes", totalizando cerca de 150 a 180 palavras.
"""
    resp = _call_gemini_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75),
        model=_cfg.GEMINI_MODEL,
        api_key=_cfg.GEMINI_API_KEY,
    )
    parsed = json.loads(resp.text)
    slug = "lenda_" + re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:24]
    scenes = [
        SceneSpec(
            index=i,
            narration=s["narration"].strip(),
            lego_prompt=f"{s['lego_prompt'].strip()}, {profile.lego_style_suffix}",
        )
        for i, s in enumerate(parsed["scenes"], start=1)
    ]
    return AdaptedScript(
        story_id=slug,
        subreddit=parsed.get("category_header", "LENDAS DO BRASIL"),
        author=parsed.get("region", "Brasil"),
        upvotes_display="4.8k",
        comments_display="612",
        hook_title_pt=parsed["hook_title_pt"].strip(),
        protagonist_lego=parsed["protagonist_lego"].strip(),
        scenes=scenes,
        youtube_title=parsed.get("youtube_title", parsed["hook_title_pt"][:62]),
        caption_text=parsed.get(
            "caption_text",
            f"Você conhecia essa lenda brasileira? Comenta sua cidade! 🇧🇷🕯️ ({profile.handle})",
        ),
        hashtags=profile.default_hashtags,
    )


def get_next_brazilian_legend(custom_topic: str | None = None) -> AdaptedScript:
    """Seleciona a próxima Lenda Brasileira inédita (do banco curado ou gerada sob medida)."""
    profile = get_channel("lendas")

    if custom_topic:
        # Verifica se bate com alguma do banco curado primeiro
        norm = custom_topic.lower()
        for item in BUILTIN_LEGENDS:
            if norm in item["id"] or norm in item["hook_title_pt"].lower():
                return _build_script_from_builtin(item, profile)
        if GEMINI_API_KEY:
            script = _generate_legend_with_gemini(custom_topic)
            _save_script(script)
            return script

    seen = _load_seen_legends()
    unseen = [item for item in BUILTIN_LEGENDS if item["id"] not in seen]
    if not unseen:
        if GEMINI_API_KEY:
            script = _generate_legend_with_gemini("Uma lenda urbana assustadora pouco conhecida do interior do Brasil")
            _save_script(script)
            return script
        # Reinicia ciclo caso todas já tenham sido usadas e não haja API key
        SEEN_LEGENDS_FILE.unlink(missing_ok=True)
        unseen = BUILTIN_LEGENDS

    chosen = unseen[0]
    _mark_legend_seen(chosen["id"])
    script = _build_script_from_builtin(chosen, profile)
    _save_script(script)
    return script


def _build_script_from_builtin(item: dict, profile) -> AdaptedScript:
    scenes: list[SceneSpec] = []
    for idx, (narration, scene_en) in enumerate(item["scenes"], start=1):
        full_prompt = f"{item['protagonist_lego']}, {scene_en}, {profile.lego_style_suffix}"
        scenes.append(SceneSpec(index=idx, narration=narration, lego_prompt=full_prompt))

    return AdaptedScript(
        story_id=item["id"],
        subreddit=item["category_header"],
        author=item["region"],
        upvotes_display="5.2k",
        comments_display="740",
        hook_title_pt=item["hook_title_pt"],
        protagonist_lego=item["protagonist_lego"],
        scenes=scenes,
        youtube_title=item["hook_title_pt"][:62],
        caption_text=f"{item['hook_title_pt']}\n\nQual a lenda mais assustadora da sua região? Comenta aí! 🇧🇷🕯️ ({profile.handle})",
        hashtags=profile.default_hashtags,
    )


def _save_script(script: AdaptedScript) -> None:
    out_file = STORIES_DIR / f"script_lendas_{script.story_id}.json"
    out_file.write_text(json.dumps(script.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
