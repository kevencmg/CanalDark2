"""Gerador de roteiro modular de longa duração (8–12 min, 1.450–1.650 palavras) e planejador de cenas 16:9."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from src.channels import get_channel
from src.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LONG_AMBIENT_DB,
    LONG_CROSSFADE_SEC,
    LONG_HORROR_STYLE_PREFIX,
    LONG_MAX_WORDS,
    LONG_MIN_WORDS,
    LONG_SCENE_MAX_SEC,
    LONG_SCENE_MIN_SEC,
    LONG_SFX_PRE_OFFSET_SEC,
    LONG_VIDEO_FPS,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    LONG_VOICE_TARGET_LUFS,
    STORIES_DIR,
)
from src.project_manifest import (
    ChapterSpec,
    LongSceneSpec,
    ProjectManifest,
    SfxCue,
    ShortHookRef,
    VideoConfig,
)
from src.reddit_fetcher import RedditStory
from src.story_adapter import (
    _convert_bullet_list_to_narrative,
    _ensure_pt_br,
    _is_mostly_english,
    _polish_pt_br_idioms,
    _sanitize_narration_text,
    detect_horror_theme,
)
from src.dynamic_rig_builder import synthesize_missing_assets_for_scenes
from src.story_director import (
    enforce_min_character_presence,
    plan_3d_scene_metadata,
    plan_visual_storyboard_with_gemini,
    validate_scene_cohesion,
)
from src.tts_generator import LongNarrationResult, WordTiming


LONG_CHAPTER_BLUEPRINT: list[dict[str, Any]] = [
    {
        "chapter_index": 0,
        "chapter_id": "cold_open",
        "title": "Cold Open — O Momento Crítico",
        "role": "cold_open",
        "ambient_profile": "cold_open_dread",
        "min_words": 95,
        "target_words": 110,
        "max_words": 130,
        "target_window": "00:00–00:45",
    },
    {
        "chapter_index": 1,
        "chapter_id": "act_1",
        "title": "Relato 1 — Ato I",
        "role": "act_1",
        "ambient_profile": "act1_unease",
        "min_words": 340,
        "target_words": 375,
        "max_words": 415,
        "target_window": "~2,5 min",
    },
    {
        "chapter_index": 2,
        "chapter_id": "act_2",
        "title": "Relato 2 — Ato II",
        "role": "act_2",
        "ambient_profile": "act2_abyss",
        "min_words": 540,
        "target_words": 600,
        "max_words": 660,
        "target_window": "~4 min",
    },
    {
        "chapter_index": 3,
        "chapter_id": "act_3",
        "title": "Relato 3 — Ato III",
        "role": "act_3",
        "ambient_profile": "act3_climax",
        "min_words": 390,
        "target_words": 425,
        "max_words": 465,
        "target_window": "~3 min",
    },
    {
        "chapter_index": 4,
        "chapter_id": "cta",
        "title": "Fechamento & CTA",
        "role": "cta",
        "ambient_profile": "outro_hollow",
        "min_words": 60,
        "target_words": 75,
        "max_words": 95,
        "target_window": "~30s",
    },
]

_CAMERA_CYCLE = (
    "slow_zoom_in",
    "pan_right",
    "drift_up_zoom",
    "slow_zoom_out",
    "pan_left",
    "drift_down_zoom",
)


def _choose_long_camera_motion(
    scene_idx: int,
    prev_motion: str = "",
    tension_score: float = 0.0,
    chapter_role: str = "",
) -> str:
    """Seleciona movimento variado para cenas 16:9 sem repetir movimento ou direção consecutiva."""
    base_idx = max(0, int(scene_idx) - 1) % len(_CAMERA_CYCLE)
    ordered = list(_CAMERA_CYCLE[base_idx:]) + list(_CAMERA_CYCLE[:base_idx])
    if tension_score >= 6.0 and "slow_zoom_in" != prev_motion:
        ordered.remove("slow_zoom_in")
        ordered.insert(0, "slow_zoom_in")
    elif chapter_role == "cta" and "slow_zoom_out" != prev_motion:
        ordered.remove("slow_zoom_out")
        ordered.insert(0, "slow_zoom_out")

    for cand in ordered:
        if cand == prev_motion:
            continue
        if prev_motion in ("pan_left", "pan_horizontal") and cand in ("pan_left", "pan_horizontal"):
            continue
        if prev_motion == "pan_right" and cand in ("pan_right", "pan_horizontal"):
            continue
        return cand
    return next((c for c in _CAMERA_CYCLE if c != prev_motion), "slow_zoom_in")


@dataclass
class DraftChapter:
    chapter_index: int
    chapter_id: str
    title: str
    role: str
    ambient_profile: str
    narration_text: str

    @property
    def word_count(self) -> int:
        return len(self.narration_text.split())


@dataclass
class LongDraftScript:
    story_id: str
    title: str
    youtube_title: str
    caption_text: str
    hashtags: list[str]
    chapters: list[DraftChapter]

    def total_words(self) -> int:
        return sum(c.word_count for c in self.chapters)

    def to_dict(self) -> dict[str, Any]:
        return {
            "story_id": self.story_id,
            "title": self.title,
            "youtube_title": self.youtube_title,
            "caption_text": self.caption_text,
            "hashtags": self.hashtags,
            "total_words": self.total_words(),
            "chapters": [
                {
                    **asdict(c),
                    "word_count": c.word_count,
                }
                for c in self.chapters
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LongDraftScript":
        chapters = []
        for idx, c in enumerate(data.get("chapters", [])):
            bp = LONG_CHAPTER_BLUEPRINT[min(idx, len(LONG_CHAPTER_BLUEPRINT) - 1)]
            chapters.append(
                DraftChapter(
                    chapter_index=int(c.get("chapter_index", bp["chapter_index"])),
                    chapter_id=str(c.get("chapter_id", bp["chapter_id"])),
                    title=str(c.get("title", bp["title"])),
                    role=str(c.get("role", bp["role"])),
                    ambient_profile=str(c.get("ambient_profile", bp["ambient_profile"])),
                    narration_text=str(c.get("narration_text", c.get("narration", ""))).strip(),
                )
            )
        return cls(
            story_id=str(data.get("story_id", "long_custom")),
            title=str(data.get("title", "Relatos Noturnos")),
            youtube_title=str(data.get("youtube_title", data.get("title", "Relatos Noturnos")))[:98],
            caption_text=str(data.get("caption_text", "")),
            hashtags=list(data.get("hashtags", [])),
            chapters=chapters,
        )


# =============================================================================
# BANCO DE EXPANSÃO / ANTOLOGIA PT-BR (FALLBACK 100% GRATUITO E DENSO)
# =============================================================================

_BUILTIN_LONG_HORROR_STORIES: list[dict[str, str]] = [
    {
        "title": "O Turno da Madrugada no Bloco C",
        "text": (
            "Aceitei cobrir o turno de vigilância noturna no antigo prédio administrativo porque o pagamento dobrava "
            "depois da meia-noite... e naquela época eu não acreditava em nada que não pudesse trancar com chave. "
            "Às duas e quinze da manhã, o corredor principal parecia interminável, iluminado apenas por lâmpadas "
            "fluorescentes frias que zumbiam como insetos presos no teto.\n\n"
            "Eu fazia a ronda pelo terceiro andar quando o rádio na minha cintura soltou um chiado seco... "
            "e logo depois veio o som inconfundível de passos arrastados vindo da escada de emergência. "
            "Apontei a lanterna para a porta corta-fogo. O vidro pequeno estava embaçado por dentro, como se alguém "
            "tivesse encostado o rosto ali segundos antes.\n\n"
            "Empurrei a barra antipânico devagar, sentindo o cheiro de poeira molhada e ferro antigo subir pelo vão. "
            "Não havia ninguém nos degraus acima... mas, três lances abaixo, uma sombra alta permaneceu imóvel "
            "sob a luz alaranjada de emergência. Quando gritei perguntando quem estava ali, a figura não respondeu "
            "com palavras... ela apenas imitou o estalo exato do meu próprio rádio e começou a subir os degraus "
            "em ritmo acelerado, dois por vez.\n\n"
            "Corri de volta para a guarita, tranquei a porta de ferro e olhei para os monitores da recepção. "
            "Todas as câmeras do terceiro andar tinham congelado na mesma imagem... mas o áudio ambiente continuava "
            "captando a respiração pesada bem do outro lado do vidro blindado."
        ),
    },
    {
        "title": "A Casa no Fim da Estrada de Terra",
        "text": (
            "Quando herdei a casa antiga do meu tio-avô no interior, pensei que o silêncio da mata fechada seria um alívio "
            "depois de anos morando no centro barulhento... mas existe um tipo de silêncio que não traz paz, ele vigia. "
            "Na primeira noite, o vento balançava as árvores lá fora com um ruído constante de folhas secas, enquanto "
            "a única lâmpada da cozinha piscava em intervalos irregulares.\n\n"
            "Por volta das três da madrugada, acordei com três batidas lentas na janela do quarto. O detalhe absurdo "
            "é que o quarto ficava no segundo andar, e não existia nenhuma árvore perto o suficiente para alcançar "
            "o vidro... apenas a parede lisa de alvenaria descascada.\n\n"
            "Fiquei imóvel debaixo do cobertor, ouvindo o rangido da madeira do corredor lá embaixo. Alguém ou alguma "
            "coisa sabia exatamente onde ficava cada tábua solta da casa. Peguei o celular, mas a tela mostrava apenas "
            "sinal morto e uma notificação antiga que eu não lembrava de ter salvo... uma gravação de áudio feita "
            "pelo meu próprio aparelho dez minutos antes.\n\n"
            "Quando apertei o play com os dedos tremendo, ouvi minha própria respiração adormecida... e então uma voz "
            "rouca, a poucos centímetros do microfone, sussurrou meu nome enquanto o ferrolho da porta dos fundos "
            "deslizava devagar por dentro.\n\n"
            "Desci as escadas segurando uma barra de ferro, mas a sala estava vazia. A porta continuava trancada com "
            "a corrente passada... porém havia pegadas úmidas de barro cinzento saindo de baixo da mesa da cozinha, "
            "contornando o sofá e parando exatamente no primeiro degrau da escada, voltadas para o andar de cima onde "
            "eu dormia."
        ),
    },
    {
        "title": "A Frequência Morta do Túnel Antigo",
        "text": (
            "Na última sexta-feira chuvosa de outubro, meu carro perdeu potência bem na entrada do túnel desativado "
            "da serra velha... aquele trecho que os moradores locais evitam até durante o dia. A chuva batia forte "
            "no para-brisa, e os faróis iluminavam apenas uma parede de neblina espessa que engolia o asfalto.\n\n"
            "Tentei girar a chave três vezes, mas o motor só respondia com um clique metálico morto, enquanto o painel "
            "piscava em vermelho fraco. De repente, o rádio do carro ligou sozinho no volume máximo, soltando uma "
            "estática cortante misturada a fragmentos de vozes distorcidas.\n\n"
            "Quando abaixei o som, percebi que o vidro lateral do passageiro estava coberto por marcas de dedos "
            "compridos deslizando devagar de fora para dentro da névoa. Travei todas as portas no mesmo segundo... "
            "mas a luz de cortesia do teto acendeu sozinha, indicando que uma das portas traseiras acabara de ser "
            "aberta.\n\n"
            "Não olhei para o retrovisor de imediato. Senti o banco de trás afundar sob um peso frio, acompanhado "
            "de um cheiro intenso de terra encharcada e ozônio. Quando finalmente criei coragem para erguer os olhos "
            "para o espelho interno, o banco parecia vazio... mas havia uma silhueta escura parada do lado de fora, "
            "no meio da pista iluminada pelas lanternas traseiras, acenando exatamente do mesmo jeito que minha "
            "irmã desaparecida costumava fazer na infância.\n\n"
            "O motor rugiu de volta à vida num tranco violento. Pisei fundo no acelerador sem olhar para trás e só "
            "parei no posto policial da rodovia principal... onde o atendente empalideceu ao ver a marca nítida de "
            "cinco dedos queimados na lataria da minha porta."
        ),
    },
]

_INDOOR_SENSORY_BRIDGES: list[str] = [
    (
        "O ar ali dentro parecia denso e gelado... como se toda a umidade da madrugada tivesse se concentrado "
        "ao redor das paredes escuras. Cada pequeno estalo da madeira soava amplificado no silêncio absoluto, "
        "obrigando meus sentidos a ficarem em alerta máximo enquanto a penumbra se fechava ao meu redor."
    ),
    (
        "Fiquei imóvel sem ousar respirar fundo, ouvindo o próprio pulso martelar nos ouvidos... porque havia algo "
        "profundamente errado na forma como as sombras se estendiam além da luz fraca. Era a sensação nítida "
        "de estar sendo observado por olhos invisíveis que aguardavam apenas o menor movimento meu."
    ),
    (
        "Um filete de luz alaranjada da rua atravessava a penumbra, cortando a poeira suspensa no ar parado... "
        "mas não bastava para revelar o que se escondia no ponto mais escuro à frente. Meu instinto gritava "
        "para recuar, ainda que a apreensão mantivesse meus pés pregados no lugar."
    ),
    (
        "Cada segundo parecia se arrastar por uma eternidade. O som abafado lá fora havia cessado por completo, "
        "substituído por uma quietude sufocante... o tipo de calma artificial que sempre antecede algo "
        "impossível de explicar racionalmente."
    ),
]

_OUTDOOR_SENSORY_BRIDGES: list[str] = [
    (
        "A neblina fria avançava rente ao chão e engolia o contorno das árvores ao redor... transformando cada "
        "sombra distante em uma silhueta ameaçadora sob o céu noturno."
    ),
    (
        "O vento cortava a escuridão aberta carregando um silêncio pesado demais para aquela hora da noite... "
        "sem grilos, sem folhas farfalhando, apenas a sensação clara de que algo acompanhava meus passos."
    ),
    (
        "Sob a claridade pálida que mal atravessava as copas escuras, o caminho à frente parecia se alongar "
        "além do normal... enquanto a distância entre mim e qualquer lugar seguro aumentava a cada passo."
    ),
    (
        "Mantive a respiração curta para não produzir nenhum som no ar gelado da noite... tentando distinguir "
        "o que era galho balançando ao vento do que permanecia completamente imóvel na escuridão."
    ),
    (
        "O cheiro forte de terra úmida e folhas esmagadas subia do terreno escuro enquanto meus pés afundavam "
        "no solo frio... e qualquer claridade distante parecia encolher diante da noite fechada."
    ),
    (
        "Mais adiante, a sombra espessa entre os troncos parecia se mover contra a direção do vento... como se "
        "algo alto contornasse nosso trajeto mantendo sempre a mesma distância exata."
    ),
    (
        "A luz amarelada de um único poste distante tremulou por dois segundos antes de enfraquecer... deixando "
        "o gramado e a linha da mata mergulhados em uma penumbra azulada impossível de decifrar."
    ),
    (
        "Cada passo sobre o cascalho seco ecoava alto demais na imensidão vazia... dando a nítida impressão de "
        "que estávamos expondo nossa posição exata para quem quer que vigiasse do escuro."
    ),
    (
        "Olhei por cima do ombro por uma fração de segundo e não vi movimento algum... mas o ar frio na nuca "
        "continuava intenso, como se alguém estivesse parado logo atrás da linha de visão."
    ),
    (
        "Até os insetos noturnos tinham parado de fazer ruído naquele trecho aberto... deixando apenas o som "
        "abafado do nosso próprio fôlego cortando a madrugada."
    ),
]

_VEHICLE_SENSORY_BRIDGES: list[str] = [
    (
        "Dentro da cabine fechada, o zumbido constante do motor não conseguia abafar o estrondo do meu próprio "
        "coração... enquanto o facho dos faróis recortava apenas poucos metros da escuridão à frente."
    ),
    (
        "A cada trecho deserto da pista, a sensação de isolamento crescia atrás do para-brisa embaçado... como se "
        "nenhuma outra pessoa estivesse acordada em quilômetros ao redor."
    ),
    (
        "Meus dedos apertaram o volante com força enquanto os olhos alternavam entre o asfalto escuro e o "
        "espelho retrovisor... aguardando qualquer reflexo fora do lugar surgir atrás do veículo."
    ),
    (
        "O som dos pneus sobre o terreno escuro parecia o único elo com a realidade... mas a escuridão dos dois "
        "lados da via dava a impressão de que algo corria paralelo fora do alcance da luz."
    ),
]

_SENSORY_ELABORATION_BRIDGES: list[str] = list(_INDOOR_SENSORY_BRIDGES)


_LONG_REDDIT_META_PREFIX_RE = re.compile(
    r"^\s*(?:"
    r"postei\s+isso\s+primeiro[^.!?]*[.!?]*"
    r"|postei\s+originalmente[^.!?]*[.!?]*"
    r"|postagem\s+cruzada[^.!?]*[.!?]*"
    r"|espreitador(?:a)?\s+de\s+longa\s+data[^.!?]*[.!?]*"
    r"|leitor(?:a)?\s+de\s+longa\s+data[^.!?]*[.!?]*"
    r"|long[\s-]+time\s+lurker[^.!?]*[.!?]*"
    r"|first[\s-]+time\s+post(?:er|ing)[^.!?]*[.!?]*"
    r"|(?:conta\s+descart[áa]vel|throwaway(?:\s+account)?(?:\s+for\s+obvious\s+reasons)?)[^.!?]*[.!?]*"
    r"|(?:desculp(?:e|em)\s+(?:a\s+formata[çc][ãa]o|os\s+erros)|sorry\s+for\s+(?:the\s+)?formatting|on\s+mobile(?:\s*,?\s*so\s+sorry)?)[^.!?]*[.!?]*"
    r"|(?:ingl[êe]s\s+n[ãa]o\s+[ée]\s+minha\s+primeira\s+l[íi]ngua|english\s+is\s+not\s+my\s+first\s+language)[^.!?]*[.!?]*"
    r")\s*",
    re.IGNORECASE,
)

_LONG_REDDIT_META_SENTENCE_RE = re.compile(
    r"(?:"
    r"\bpostei\s+isso\s+primeiro\b"
    r"|\bpostei\s+originalmente\b"
    r"|\bespreitador(?:a)?\s+de\s+longa\s+data\b"
    r"|\bnunca\s+comenta(?:va|ndo)?\b"
    r"|\blong[\s-]+time\s+lurker\b"
    r"|\bfirst[\s-]+time\s+post(?:er|ing)\b"
    r"|\bthrowaway(?:\s+account)?\b"
    r"|\bconta\s+descart[áa]vel\b"
    r"|\bdesculp(?:e|em)\s+(?:a\s+formata[çc][ãa]o|se\s+o\s+post\s+ficar\s+longo)\b"
    r"|\bon\s+mobile\s+so\s+sorry\b"
    r"|\bcross[\s-]?post(?:ed|ando)?\b"
    r")",
    re.IGNORECASE,
)


def _strip_long_reddit_meta(text: str) -> str:
    """Remove frases e prefixos meta de abertura típicos de posts do Reddit nos capítulos longos."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    # Remove prefixos encadeados no início do parágrafo
    cleaned = raw
    for _ in range(4):
        nxt = _LONG_REDDIT_META_PREFIX_RE.sub("", cleaned).strip()
        if nxt == cleaned:
            break
        cleaned = nxt

    sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", cleaned) if s.strip()]
    if len(sents) > 1:
        kept = [s for s in sents if not _LONG_REDDIT_META_SENTENCE_RE.search(s)]
        if kept:
            cleaned = " ".join(kept).strip()
    return cleaned


def _sanitize_chapter_paragraphs(text: str) -> str:
    """Limpa parágrafo a parágrafo antes do TTS/legendas preservando as quebras de respiro."""
    paras = [p.strip() for p in re.split(r"\n{2,}", text or "") if p.strip()]
    cleaned: list[str] = []
    for p in paras:
        stripped = _strip_long_reddit_meta(p)
        if not stripped:
            continue
        sanitized = _sanitize_narration_text(stripped)
        if sanitized and not _LONG_REDDIT_META_SENTENCE_RE.search(sanitized):
            cleaned.append(sanitized)
        elif sanitized and not cleaned and len(paras) == 1:
            cleaned.append(sanitized)
    return "\n\n".join(cleaned)


def _word_count(text: str) -> int:
    return len(text.split())


def _split_sentences_preserving_pauses(text: str) -> list[str]:
    clean = re.sub(r"\r\n?", "\n", text).strip()
    parts = [p.strip() for p in re.split(r"(?<=[.!?…])\s+|\n+", clean) if p.strip()]
    return parts


def _extract_cold_open_from_stories(stories_pt: list[dict[str, str]], target_words: int = 110) -> str:
    """Extrai o momento de maior tensão das histórias para formar o Cold Open (00:00–00:45) sem introdução genérica."""
    tension_re = re.compile(
        r"(sussurr|passos|batida|porta|espelho|sombra|vulto|corri|estática|rádio|grit|sangue|olh|parado|frio|"
        r"escada|vidro|tranc|madrugada|3h|três da|dedos|respiração)",
        re.IGNORECASE,
    )
    candidates: list[tuple[int, str]] = []
    for st in stories_pt:
        sents = _split_sentences_preserving_pauses(st["text"])
        for i in range(len(sents)):
            window = " ".join(sents[i : i + 3])
            wc = _word_count(window)
            if 45 <= wc <= 125:
                score = len(tension_re.findall(window)) * 3 + (2 if "..." in window else 0)
                candidates.append((score, window))

    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        chosen = candidates[0][1]
    else:
        chosen = (
            "As luzes do corredor apagaram de repente... e, no silêncio absoluto da madrugada, ouvi três batidas "
            "lentas do lado de dentro da porta trancada. Antes que eu pudesse alcançar a lanterna, algo sussurrou "
            "meu nome na escuridão."
        )

    hook_tail = (
        "\n\nO que você está prestes a ouvir começou como uma noite comum... até que cada porta trancada "
        "deixou de ser proteção. Fique até o último segundo, porque o desfecho muda tudo o que você imagina."
    )
    combined = f"{chosen.strip()}{hook_tail}"
    words = combined.split()
    if len(words) > 125:
        combined = " ".join(words[:118]).rstrip(",;:") + "..."
    return combined


def _pick_unique_sensory_bridge(
    chapter_text: str,
    seed_offset: int,
    used_bridges: set[str] | None = None,
) -> str:
    """Escolhe uma ponte sensorial coerente com o ambiente do capítulo sem repetir entre capítulos."""
    cat, _ = _detect_chapter_env_context(chapter_text)
    if cat == "vehicle":
        pool = _VEHICLE_SENSORY_BRIDGES
    elif cat.startswith("outdoor_"):
        pool = _OUTDOOR_SENSORY_BRIDGES
    else:
        pool = _INDOOR_SENSORY_BRIDGES

    used = used_bridges if used_bridges is not None else set()
    n = len(pool)
    for off in range(n):
        cand = pool[(seed_offset + off) % n]
        if cand not in used and cand not in chapter_text:
            used.add(cand)
            return cand
    for off in range(n):
        cand = pool[(seed_offset + off) % n]
        if cand not in chapter_text:
            used.add(cand)
            return cand
    return pool[seed_offset % n]


def _adjust_chapter_word_count(
    text: str,
    min_w: int,
    max_w: int,
    seed_offset: int = 0,
    used_bridges: set[str] | None = None,
) -> str:
    """Ajusta deterministicamente o texto do capítulo para caber no intervalo sem truncar frases ao meio."""
    cur = re.sub(r"\r\n?", "\n", text).strip()
    wc = _word_count(cur)
    used = used_bridges if used_bridges is not None else set()

    # Expande usando pontes sensoriais atmosféricas distintas e coerentes com o ambiente
    bridge_idx = seed_offset
    attempts = 0
    while wc < min_w and attempts < 8:
        bridge = _pick_unique_sensory_bridge(cur, bridge_idx, used_bridges=used)
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cur) if p.strip()]
        insert_pos = max(1, len(paragraphs) // 2)
        paragraphs.insert(insert_pos, bridge)
        cur = "\n\n".join(paragraphs)
        wc = _word_count(cur)
        bridge_idx += 1
        attempts += 1

    # Enxuga frases finais ou excedentes se ultrapassar max_w, preservando fechamento limpo
    if wc > max_w:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cur) if p.strip()]
        out_paras: list[str] = []
        acc = 0
        for para in paragraphs:
            sents = _split_sentences_preserving_pauses(para)
            kept_sents: list[str] = []
            for s in sents:
                sw = _word_count(s)
                if acc + sw <= max_w or acc < min_w:
                    kept_sents.append(s)
                    acc += sw
                else:
                    break
            if kept_sents:
                out_paras.append(" ".join(kept_sents))
            if acc >= max_w:
                break
        cur = "\n\n".join(out_paras).strip()

    return cur


def _calibrate_total_words(
    chapters: list[DraftChapter],
    used_bridges: set[str] | None = None,
) -> list[DraftChapter]:
    """Garante que o somatório total de palavras fique estritamente entre 1.450 e 1.650 palavras."""
    total = sum(c.word_count for c in chapters)
    if LONG_MIN_WORDS <= total <= LONG_MAX_WORDS:
        return chapters

    used = used_bridges if used_bridges is not None else set()
    # Ajusta preferencialmente os Atos 2, 3 e 1 (preservando Cold Open e CTA intactos)
    adjustable_order = [2, 3, 1]
    guard = 0
    while total < LONG_MIN_WORDS and guard < 12:
        ch_idx = adjustable_order[guard % len(adjustable_order)]
        ch = chapters[ch_idx]
        bridge = _pick_unique_sensory_bridge(ch.narration_text, guard + ch_idx, used_bridges=used)
        paras = [p.strip() for p in re.split(r"\n{2,}", ch.narration_text) if p.strip()]
        paras.insert(max(1, len(paras) // 2), bridge)
        ch.narration_text = "\n\n".join(paras)
        total = sum(c.word_count for c in chapters)
        guard += 1

    guard = 0
    while total > LONG_MAX_WORDS and guard < 18:
        # Remove última frase do capítulo mais inchado entre os atos 2, 3, 1
        ch = max((chapters[i] for i in adjustable_order), key=lambda c: c.word_count)
        paras = [p.strip() for p in re.split(r"\n{2,}", ch.narration_text) if p.strip()]
        if len(paras) > 1:
            last_sents = _split_sentences_preserving_pauses(paras[-1])
            if len(last_sents) > 1:
                last_sents.pop()
                paras[-1] = " ".join(last_sents)
            else:
                paras.pop()
            ch.narration_text = "\n\n".join(paras)
        else:
            sents = _split_sentences_preserving_pauses(ch.narration_text)
            if len(sents) > 3:
                sents.pop()
                ch.narration_text = " ".join(sents)
            else:
                break
        total = sum(c.word_count for c in chapters)
        guard += 1

    return chapters


def _generate_long_draft_with_gemini(
    stories: list[RedditStory] | None,
    topic: str | None,
    channel_key: str,
) -> LongDraftScript:
    """Usa Gemini API para gerar roteiro de terror longo (1.450–1.650 palavras) nos 5 capítulos obrigatórios."""
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    profile = get_channel(channel_key)

    source_context = ""
    if stories:
        blocks = []
        for i, st in enumerate(stories[:3], start=1):
            blocks.append(f"Relato Fonte {i} (r/{st.subreddit} - {st.title}):\n{st.selftext[:2400]}")
        source_context = "\n\n".join(blocks)
    elif topic:
        source_context = f"Tema central solicitado: {topic}"
    else:
        source_context = (
            "Crie 3 relatos de terror psicológico/sobrenatural em primeira pessoa interligados por atmosfera sombria "
            "no Brasil (turnos noturnos, casas antigas, estradas desertas)."
        )

    system_instruction = (
        f"Você é o roteirista-chefe do canal de terror narrado '{profile.display_name}'.\n"
        "Escreva um roteiro completo em Português do Brasil (PT-BR) para um vídeo longo de 8 a 12 minutos (~150 palavras/min).\n"
        "REGRAS OBRIGATÓRIAS:\n"
        "1. O texto TOTAL somando os 5 capítulos deve ter ESTRITAMENTE entre 1.480 e 1.620 palavras.\n"
        "2. Use pausas dramáticas com '...' e quebras de parágrafo '\\n\\n' para respiração na narração.\n"
        "3. Divida exatamente nos 5 capítulos abaixo:\n"
        "   - Capítulo 0 (cold_open): 100 a 120 palavras. Gancho direto extraído do momento de maior tensão da história, SEM introdução genérica, SEM 'olá pessoal' ou vinheta.\n"
        "   - Capítulo 1 (act_1): 350 a 400 palavras. Relato 1 / Ato I — história direta e rápida para prender atenção logo nos primeiros minutos.\n"
        "   - Capítulo 2 (act_2): 550 a 650 palavras. Relato 2 / Ato II — desenvolvimento denso, construção atmosférica, detalhes sensoriais e reviravolta central.\n"
        "   - Capítulo 3 (act_3): 400 a 450 palavras. Relato 3 / Ato III — clímax perturbador e desfecho de alto impacto.\n"
        "   - Capítulo 4 (cta): 65 a 85 palavras. Fechamento & CTA — pergunta aberta para estimular comentários e gancho misterioso para o próximo vídeo.\n"
        "4. Retorne APENAS JSON válido seguindo exatamente o schema solicitado."
    )

    prompt = f"""
Material-base:
{source_context}

Retorne APENAS este JSON:
{{
  "title": "Título dramático do episódio em PT-BR",
  "youtube_title": "Título SEO para YouTube (máx 90 caracteres, SEM #shorts)",
  "caption_text": "Descrição envolvente de 2 a 3 linhas em PT-BR convidando para comentar",
  "chapters": [
    {{"chapter_index": 0, "title": "Cold Open — O Momento Crítico", "narration_text": "..."}},
    {{"chapter_index": 1, "title": "Relato 1 — Ato I", "narration_text": "..."}},
    {{"chapter_index": 2, "title": "Relato 2 — Ato II", "narration_text": "..."}},
    {{"chapter_index": 3, "title": "Relato 3 — Ato III", "narration_text": "..."}},
    {{"chapter_index": 4, "title": "Fechamento & CTA", "narration_text": "..."}}
  ]
}}
"""

    response = _call_gemini_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.75,
        ),
        model=_cfg.GEMINI_MODEL,
        api_key=_cfg.GEMINI_API_KEY,
    )
    parsed = json.loads(response.text)
    raw_chapters = parsed.get("chapters", [])
    if len(raw_chapters) != 5:
        raise ValueError(f"Gemini retornou {len(raw_chapters)} capítulos em vez de 5.")

    chapters: list[DraftChapter] = []
    for idx, bp in enumerate(LONG_CHAPTER_BLUEPRINT):
        item = raw_chapters[idx]
        txt = _convert_bullet_list_to_narrative(str(item.get("narration_text", "")).strip())
        txt = _ensure_pt_br(_sanitize_chapter_paragraphs(txt))
        txt = _sanitize_chapter_paragraphs(_polish_pt_br_idioms(txt))
        chapters.append(
            DraftChapter(
                chapter_index=bp["chapter_index"],
                chapter_id=bp["chapter_id"],
                title=str(item.get("title") or bp["title"]).strip(),
                role=bp["role"],
                ambient_profile=bp["ambient_profile"],
                narration_text=txt,
            )
        )

    chapters = _calibrate_total_words(chapters)
    title_pt = _polish_pt_br_idioms(_ensure_pt_br(str(parsed.get("title", "Três Relatos da Madrugada")).strip()))
    yt_title = _polish_pt_br_idioms(_ensure_pt_br(str(parsed.get("youtube_title", title_pt)).strip()))
    yt_title = re.sub(r"#shorts\b", "", yt_title, flags=re.IGNORECASE).strip()[:95]
    story_id = f"long_{stories[0].post_id}" if stories else "long_gemini"

    return LongDraftScript(
        story_id=story_id,
        title=title_pt,
        youtube_title=yt_title,
        caption_text=str(parsed.get("caption_text", f"Qual dos três relatos te deu mais arrepio? Comente abaixo! ({profile.handle})")).strip(),
        hashtags=list(profile.long_default_hashtags or profile.default_hashtags),
        chapters=chapters,
    )


def _generate_long_draft_fallback(
    stories: list[RedditStory] | None,
    topic: str | None,
    channel_key: str,
) -> LongDraftScript:
    """Modo gratuito local: combina relatos traduzidos ou antologia PT-BR calibrada em 1.450–1.650 palavras."""
    profile = get_channel(channel_key)
    prepared: list[dict[str, str]] = []

    if stories:
        for st in stories[:3]:
            needs_tx = (st.lang != "pt") or _is_mostly_english(st.title) or _is_mostly_english(st.selftext)
            t_pt = _sanitize_narration_text(_polish_pt_br_idioms(_ensure_pt_br(st.title, force_translate=needs_tx)))
            b_pt = _sanitize_chapter_paragraphs(_polish_pt_br_idioms(_ensure_pt_br(st.selftext, force_translate=needs_tx)))
            prepared.append({"title": t_pt, "text": b_pt})

    while len(prepared) < 3:
        fallback_item = dict(_BUILTIN_LONG_HORROR_STORIES[len(prepared) % len(_BUILTIN_LONG_HORROR_STORIES)])
        fallback_item["text"] = _sanitize_chapter_paragraphs(fallback_item["text"])
        prepared.append(fallback_item)

    # Ordena o relato mais denso para o Ato II (~4 min)
    prepared_sorted = sorted(prepared[:3], key=lambda x: _word_count(x["text"]), reverse=True)
    act2_story = prepared_sorted[0]
    act1_story = prepared_sorted[1]
    act3_story = prepared_sorted[2]

    cold_open_txt = _sanitize_chapter_paragraphs(
        _extract_cold_open_from_stories([act2_story, act3_story, act1_story], target_words=110)
    )

    act1_intro = (
        f"Nosso primeiro relato começa de forma simples... mas termina onde ninguém gostaria de estar sozinho. "
        f"{act1_story['text']}"
    )
    act2_intro = (
        f"O segundo relato aconteceu dias depois, e os detalhes a seguir exigem atenção total... porque cada ruído "
        f"tinha um propósito.\n\n{act2_story['text']}"
    )
    act3_intro = (
        f"Para encerrar esta noite, o último relato guarda a imagem mais perturbadora de todas... e até hoje não "
        f"existe explicação oficial para o que foi encontrado.\n\n{act3_story['text']}"
    )
    cta_txt = (
        "Se você sobreviveu até aqui no escuro... agora eu preciso saber a sua opinião.\n\n"
        "Qual desses três acontecimentos você acha que foi o mais impossível de enfrentar sozinho? "
        "Deixe sua teoria nos comentários aqui embaixo e conte se você já ouviu algo estranho depois da meia-noite.\n\n"
        "No próximo vídeo, vamos abrir um arquivo ainda mais bizarro sobre uma ligação recebida de dentro de uma "
        "casa vazia... inscreva-se para não ficar de fora."
    )

    raw_texts = [cold_open_txt, act1_intro, act2_intro, act3_intro, cta_txt]
    used_bridges: set[str] = set()
    chapters: list[DraftChapter] = []
    for idx, bp in enumerate(LONG_CHAPTER_BLUEPRINT):
        adjusted = _adjust_chapter_word_count(
            _sanitize_chapter_paragraphs(raw_texts[idx]),
            min_w=bp["min_words"],
            max_w=bp["max_words"],
            seed_offset=idx * 2,
            used_bridges=used_bridges,
        )
        chapters.append(
            DraftChapter(
                chapter_index=bp["chapter_index"],
                chapter_id=bp["chapter_id"],
                title=bp["title"],
                role=bp["role"],
                ambient_profile=bp["ambient_profile"],
                narration_text=_sanitize_chapter_paragraphs(adjusted),
            )
        )

    chapters = _calibrate_total_words(chapters, used_bridges=used_bridges)
    base_title = topic.strip() if topic else act2_story["title"]
    yt_title = f"{base_title[:72]} — 3 Relatos de Terror Reais"[:95]
    story_id = f"long_{stories[0].post_id}" if stories else "long_antologia"

    return LongDraftScript(
        story_id=story_id,
        title=base_title,
        youtube_title=yt_title,
        caption_text=(
            f"Três relatos sombrios para ouvir no escuro. Qual momento te deixou mais tenso? "
            f"Comente! ({profile.handle})"
        ),
        hashtags=list(profile.long_default_hashtags or profile.default_hashtags),
        chapters=chapters,
    )


def generate_long_draft_script(
    stories: list[RedditStory] | None = None,
    topic: str | None = None,
    channel_key: str = "terror",
) -> LongDraftScript:
    """Gera e salva o roteiro modular de 5 capítulos (1.450–1.650 palavras)."""
    if GEMINI_API_KEY:
        try:
            draft = _generate_long_draft_with_gemini(stories=stories, topic=topic, channel_key=channel_key)
        except Exception as exc:
            print(f"[Aviso] Gemini indisponível para roteiro longo ({exc}). Usando gerador local PT-BR...")
            draft = _generate_long_draft_fallback(stories=stories, topic=topic, channel_key=channel_key)
    else:
        draft = _generate_long_draft_fallback(stories=stories, topic=topic, channel_key=channel_key)

    out_path = STORIES_DIR / f"long_script_{channel_key}_{draft.story_id}.json"
    out_path.write_text(json.dumps(draft.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return draft


def load_long_draft_file(path: str | Path) -> LongDraftScript:
    """Carrega um JSON de roteiro longo ou converte um `project_manifest.json` existente em LongDraftScript."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "video_config" in data and "chapters" in data:
        manifest = ProjectManifest.from_dict(data)
        return LongDraftScript(
            story_id=manifest.story_id,
            title=manifest.title,
            youtube_title=manifest.video_config.youtube_title or manifest.title,
            caption_text=manifest.video_config.caption_text,
            hashtags=list(manifest.video_config.hashtags),
            chapters=[
                DraftChapter(
                    chapter_index=ch.chapter_index,
                    chapter_id=ch.chapter_id,
                    title=ch.title,
                    role=ch.role,
                    ambient_profile=ch.ambient_profile,
                    narration_text=ch.narration_text,
                )
                for ch in manifest.chapters
            ],
        )
    return LongDraftScript.from_dict(data)


# =============================================================================
# SEGMENTAÇÃO DE CENAS (8–12s), PROMPTS TRAVADOS, SFX (-0.5s) & SHORT HOOKS
# =============================================================================

_EXPLICIT_INDOOR_ROOM_RE = re.compile(
    r"\b(?:quarto|cama|banheiro|espelho|corredor|pr[ée]dio|elevador|cozinha|sala|sof[áa]|por[ãa]o|s[óo]t[ãa]o|escrit[óo]rio|guarita|recep[çc][ãa]o)\b",
    re.IGNORECASE,
)
_VEHICLE_CTX_RE = re.compile(
    r"\b(?:carro|caminhonete|picape|pickup|4x4|jipe|suv|volante|retrovisor|para-brisa|parabrisa|farol|far[óo]is|t[úu]nel|banco\s+de\s+tr[áa]s|banco\s+do\s+passageiro|cabine|acelerei|acelerador)\b",
    re.IGNORECASE,
)

_VEHICLE_ENV_VARIANTS: tuple[str, ...] = (
    "POV from inside a dark car windshield with warm amber headlights cutting through dense misty rural road",
    "car headlights illuminating tall dark pine trees along the edge of a lonely night asphalt road",
    "dim interior car rearview mirror reflecting an empty pitch-black highway and faint red tail light glow",
    "deserted roadside shoulder at night beside a parked dark vehicle surrounded by swirling slate-blue fog",
    "dark car dashboard and rain-streaked side window revealing shadowy roadside woods at night",
)

_VISUAL_ENV_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("outdoor_park",
     re.compile(r"\b(?:parque|gramado|pra[çc]a|bosque|jardim|campo\s+aberto|campinho)\b", re.I),
     "wide dark nocturnal urban park with silhouetted trees, damp grass expanse, and distant warm amber streetlamp glow"),
    ("outdoor_forest",
     re.compile(r"\b(?:floresta|mata|trilha|[áa]rvores?|pinheiros?|acampamento|barraca|clareira|mato)\b", re.I),
     "dense nocturnal woodland trail bordered by tall jagged pine silhouettes and cold slate-blue mist"),
    ("vehicle",
     re.compile(r"\b(?:carro|caminhonete|picape|pickup|volante|retrovisor|para-brisa|parabrisa|farol|far[óo]is|t[úu]nel|banco\s+de\s+tr[áa]s|cabine)\b", re.I),
     _VEHICLE_ENV_VARIANTS[0]),
    ("outdoor_road",
     re.compile(r"\b(?:estrada|estradas\s+de\s+terra|rodovia|pista|asfalto|serra|acostamento)\b", re.I),
     "lonely rural night road disappearing into dense slate-blue mist bordered by tall tree silhouettes and wooden posts"),
    ("outdoor_weather",
     re.compile(r"\b(?:neblina|n[ée]voa|chuva|tempestade|garoa|vento\s+frio)\b", re.I),
     "open misty night landscape under pale cold moonlight with drifting fog banks and dark tree silhouettes"),
    ("indoor",
     re.compile(r"\b(?:corredor|pr[ée]dio|elevador|fluorescente)\b", re.I),
     "long narrow abandoned institutional corridor with a flickering warm orange ceiling bulb at the far end"),
    ("indoor",
     re.compile(r"\b(?:escada|degrau|corta-fogo|andar|subir)\b", re.I),
     "steep concrete stairwell descending into pitch darkness lit by a dim red emergency exit glow"),
    ("indoor",
     re.compile(r"\b(?:quarto|cama|cobertor|dorm|acord)\b", re.I),
     "dimly lit bedroom interior with deep charcoal corners, a pale moonlight rectangle on the floor and tall window frame"),
    ("indoor",
     re.compile(r"\b(?:espelho|reflexo|banheiro|pia)\b", re.I),
     "cracked wall mirror in a shadowy bathroom reflecting an eerie dimly lit room behind a lone dark silhouette"),
    ("indoor",
     re.compile(r"\b(?:janela|vidro|cortina|fresta)\b", re.I),
     "dark interior window overlooking moonlit trees, faint condensation and a shadowy silhouette outside the glass"),
    ("indoor",
     re.compile(r"\b(?:porta|ferrolho|fechadura|guarita|corrente|chave)\b", re.I),
     "heavy ajar wooden or iron door revealing a pitch-black gap and subtle warm orange rim light along the doorframe"),
    ("indoor",
     re.compile(r"\b(?:cozinha|mesa|sala|sof[áa]|por[ãa]o|s[óo]t[ãa]o|escrit[óo]rio)\b", re.I),
     "quiet nocturnal house room in deep slate shadow with a single warm lamp casting long dramatic silhouettes"),
    ("indoor",
     re.compile(r"\b(?:r[áa]dio|celular|tela|monitor|c[âa]mera|[áa]udio|grava[çc][ãa]o)\b", re.I),
     "dark desk or glowing screen casting cold pale light against deep charcoal shadows with red indicator LED"),
]

_VISUAL_ENV_MAP: list[tuple[re.Pattern[str], str]] = [
    (pat, desc) for _, pat, desc in _VISUAL_ENV_RULES
]

_VISUAL_ACTION_MAP: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?:no\s+alto\s+d[aeo]|copa\s+d[aeo]|em\s+cima\s+d[aeo]\s+[áa]rvore|torre\s+de\s+vigia|no\s+telhado|empoleirad|olhando\s+de\s+cima)", re.I),
     "eerie humanoid silhouette perched high above in dark branches or tower watching motionless from above"),
    (re.compile(r"(?:cabana|chal[ée]|casebre|casa\s+abandonada|galp[ãa]o|celeiro)", re.I),
     "isolated weathered wooden cabin in deep night woods with a single dim amber window glowing in the fog"),
    (re.compile(r"(?:cervo|veado|alce|cachorro|c[ãa]o|lobo|coiote|animal\s+estranho|bicho|coruja|corvo|uivo|latid)", re.I),
     "unnatural gaunt animal silhouette standing frozen in the mist with eerie pale reflective eyes"),
    (re.compile(r"(?:(?:janela|vidra[çc]a|porta|batente).{0,45}(?:silhueta|vulto|rosto|sombra|figura|olhando|parad[oa]|espiando)|(?:silhueta|vulto|rosto|sombra|figura|espiando).{0,45}(?:janela|vidra[çc]a|porta|batente))", re.I),
     "ominous shadowy silhouette pressed close outside a dark window or ajar doorframe with faint rim light"),
    (re.compile(r"(?:criatura|skinwalker|wendigo|crawler|monstro|p[áa]lid[oa]|esgui[oa]|curvad[oa]|olhos\s+brilh)", re.I),
     "tall gaunt pale-limbed creature half-hidden in darkness with two faint glowing eyes staring forward"),
    (re.compile(r"(lanterna|luz|olhou|olhei|viu|vi|apontei)", re.I),
     "lone protagonist silhouette holding a narrow flashlight beam piercing deep shadows"),
    (re.compile(r"(vulto|sombra|figura|estranho|alguém|olhos)", re.I),
     "tall motionless dark figure standing half-hidden in the background fog with subtle warm rim highlight"),
    (re.compile(r"(corri|corre|fug|passos|aceler)", re.I),
     "tense lone silhouette mid-stride retreating down the dark space with dramatic diagonal shadows"),
    (re.compile(r"(sussurr|ouvi|rádio|estática|respiração|batida)", re.I),
     "frozen tense silhouette listening intently in the dark stillness, heightened suspense framing"),
    (re.compile(r"(pegadas|barro|dedos|marca|queimad)", re.I),
     "dramatic low-angle close composition focusing on eerie traces on the cold ground lit by warm orange accent"),
]


def _detect_chapter_env_context(chapter_text: str) -> tuple[str, str]:
    """Determina o cenário predominante do capítulo (parque/floresta/estrada/veículo vs. interno)."""
    txt = str(chapter_text or "")
    if not txt.strip():
        return ("", "")

    scores: dict[str, int] = {}
    first_desc: dict[str, str] = {}
    has_vehicle = bool(_VEHICLE_CTX_RE.search(txt))
    for cat, pat, desc in _VISUAL_ENV_RULES:
        if cat == "vehicle" and not has_vehicle:
            continue
        hits = len(pat.findall(txt))
        if hits:
            scores[cat] = scores.get(cat, 0) + hits
            first_desc.setdefault(cat, desc)

    outdoor_cats = ("outdoor_park", "outdoor_forest", "outdoor_road", "outdoor_weather")
    outdoor_total = sum(scores.get(c, 0) for c in outdoor_cats)
    vehicle_total = scores.get("vehicle", 0)
    indoor_total = scores.get("indoor", 0)

    if vehicle_total >= 2 and vehicle_total >= indoor_total:
        return ("vehicle", first_desc["vehicle"])
    if outdoor_total > 0 and outdoor_total >= indoor_total:
        best_out = max((c for c in outdoor_cats if scores.get(c, 0) > 0), key=lambda c: scores[c])
        return (best_out, first_desc[best_out])
    if vehicle_total > 0 and vehicle_total > indoor_total:
        return ("vehicle", first_desc["vehicle"])
    if indoor_total > 0:
        return ("indoor", first_desc["indoor"])
    return ("", "")

_SFX_KEYWORD_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("stinger", re.compile(r"^(susto|choque|grit|sangue|queimad|impossível|apareceu|paralis|morto|escuridão|desaparec)", re.I)),
    ("knock", re.compile(r"^(batida|batidas|bateu|bater|bateram|pancada|estalo|ferrolho|tranc)", re.I)),
    ("door_creak", re.compile(r"^(porta|rangido|abriu|entreaberta|dobradiça|corrente)", re.I)),
    ("footsteps", re.compile(r"^(passos|pegadas|degraus|corri|correr|andou|caminh|subir|desci)", re.I)),
    ("static", re.compile(r"^(rádio|estática|chiado|sinal|monitor|câmera|tela|frequência)", re.I)),
    ("heartbeat", re.compile(r"^(pulso|coração|ofegante|respiração|tremendo|pânico)", re.I)),
    ("whisper", re.compile(r"^(sussurr|voz|vozes|chamou|nome|murmúr)", re.I)),
    ("wind", re.compile(r"^(vento|neblina|névoa|chuva|folhas|serra|noite)", re.I)),
    ("glass_break", re.compile(r"^(vidro|espelho|janela|estilhaç|trinc)", re.I)),
]


def _build_scene_visual_prompt(
    narration: str,
    scene_id: int,
    chapter_role: str,
    style_prefix: str,
    chapter_text: str = "",
) -> str:
    """Constrói visual_prompt iniciando exatamente com `style_prefix` travado + ambientação coerente com cena e capítulo."""
    chap_cat, chap_desc = _detect_chapter_env_context(chapter_text)
    has_scene_vehicle = bool(_VEHICLE_CTX_RE.search(narration))
    has_explicit_room = bool(_EXPLICIT_INDOOR_ROOM_RE.search(narration))

    matched_cat = ""
    env_desc = ""
    for cat, pat, desc in _VISUAL_ENV_RULES:
        if cat == "vehicle" and not has_scene_vehicle and chap_cat != "vehicle":
            continue
        if pat.search(narration):
            matched_cat = cat
            env_desc = desc
            break

    # Mantém cenário externo/veicular do capítulo quando a frase neutra não menciona cômodo fechado
    if (chap_cat.startswith("outdoor_") or chap_cat == "vehicle") and not has_explicit_room:
        if not env_desc or matched_cat == "indoor":
            matched_cat = chap_cat
            env_desc = chap_desc

    if not env_desc:
        env_desc = chap_desc or (
            "atmospheric dark interior room with deep slate shadows and selective warm amber doorway light"
        )
        if not matched_cat and chap_cat:
            matched_cat = chap_cat

    if matched_cat == "vehicle":
        low_n = narration.lower()
        if "retrovisor" in low_n or "espelho" in low_n:
            env_desc = _VEHICLE_ENV_VARIANTS[2]
        elif "acostamento" in low_n or "estacion" in low_n or "parado" in low_n:
            env_desc = _VEHICLE_ENV_VARIANTS[3]
        elif "pinheir" in low_n or "farol" in low_n or "faróis" in low_n or "farois" in low_n:
            env_desc = _VEHICLE_ENV_VARIANTS[1]
        elif "chuva" in low_n or "janela" in low_n or "painel" in low_n:
            env_desc = _VEHICLE_ENV_VARIANTS[4]
        else:
            env_desc = _VEHICLE_ENV_VARIANTS[(scene_id - 1) % len(_VEHICLE_ENV_VARIANTS)]

    act_desc = "clean minimalist human silhouette framed off-center in eerie stillness"
    for pat, desc in _VISUAL_ACTION_MAP:
        if pat.search(narration):
            act_desc = desc
            break

    if matched_cat.startswith("outdoor_") or matched_cat == "vehicle":
        compositions = (
            "wide establishing composition",
            "low-angle suspense perspective",
            "cinematic side-profile composition",
            "deep misty horizon perspective",
        )
    else:
        compositions = (
            "wide establishing composition",
            "low-angle suspense perspective",
            "over-the-shoulder silhouette framing",
            "deep corridor vanishing point view",
            "cinematic side-profile composition",
        )
    comp = compositions[(scene_id - 1) % len(compositions)]

    if chapter_role == "cold_open":
        mood_tag = "high-tension horror peak moment, selective red-orange rim light"
    elif chapter_role == "act_3":
        mood_tag = "climactic dread, stark contrast between charcoal shadows and warm ember accent"
    elif chapter_role == "cta":
        mood_tag = "haunting lingering aftermath, quiet empty horizon with fading warm streetlamp"
    else:
        mood_tag = "subtle eerie suspense atmosphere, deep painterly shadows"

    return f"{style_prefix.strip()} {env_desc}, {act_desc}, {comp}, {mood_tag}."


_LLM_INDOOR_LEAK_RE = re.compile(
    r"\b(?:corridor|hallway|bedroom|living\s+room|kitchen|bathroom|doorway|stairwell|basement)\b",
    re.IGNORECASE,
)
_LLM_VEHICLE_LEAK_RE = re.compile(
    r"\b(?:car|vehicle|truck|pickup|headlights?|windshield|sedan|suv)\b",
    re.IGNORECASE,
)


def _maybe_enrich_visual_prompts_with_gemini(
    scenes: list[LongSceneSpec],
    style_prefix: str,
    chapter_texts: dict[int, str] | None = None,
) -> None:
    """Opcionalmente refina as descrições visuais via Gemini em lotes grandes mantendo coerência externo/interno."""
    if not GEMINI_API_KEY or not scenes:
        return
    try:
        from google.genai import types

        import src.config as _cfg
        from src.gemini_client import _call_gemini_with_retry

        ch_map = chapter_texts or {}
        batch_size = 30
        for start in range(0, len(scenes), batch_size):
            batch = scenes[start : start + batch_size]
            payload = []
            for sc in batch:
                chap_cat, _ = _detect_chapter_env_context(ch_map.get(sc.chapter_index, ""))
                item: dict[str, Any] = {"scene_id": sc.scene_id, "narration": sc.narration}
                if chap_cat and not _EXPLICIT_INDOOR_ROOM_RE.search(sc.narration):
                    item["setting_hint"] = chap_cat
                payload.append(item)
            prompt = (
                "Generate concise visual scene descriptions in ENGLISH (14 to 24 words each) for a minimalist 2D dark flat "
                "vector horror illustration. Respect any setting_hint (keep outdoor/park/forest/road scenes outdoors without "
                "hallways, bedrooms, or unexpected cars). Describe ONLY the concrete location, lighting accent, and silhouette "
                "action. Do NOT include any style prefix or text overlays.\n"
                f"Input JSON:\n{json.dumps(payload, ensure_ascii=False)}\n"
                'Return ONLY a JSON object: {"items": [{"scene_id": 1, "scene_desc": "..."}]}'
            )
            resp = _call_gemini_with_retry(
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.6,
                ),
                model=_cfg.GEMINI_MODEL,
                api_key=_cfg.GEMINI_API_KEY,
            )
            parsed = json.loads(resp.text)
            by_id = {int(it["scene_id"]): str(it["scene_desc"]).strip() for it in parsed.get("items", []) if it.get("scene_desc")}
            for sc in batch:
                desc = by_id.get(sc.scene_id)
                if not desc:
                    continue
                ch_txt = ch_map.get(sc.chapter_index, "")
                chap_cat, _ = _detect_chapter_env_context(ch_txt)
                has_room = bool(_EXPLICIT_INDOOR_ROOM_RE.search(sc.narration))
                has_veh = bool(_VEHICLE_CTX_RE.search(sc.narration)) or chap_cat == "vehicle"
                if chap_cat.startswith("outdoor_") and not has_room and _LLM_INDOOR_LEAK_RE.search(desc):
                    continue
                if not has_veh and _LLM_VEHICLE_LEAK_RE.search(desc):
                    continue
                sc.visual_prompt = f"{style_prefix.strip()} {desc.lstrip(',. ')}"
    except Exception as exc:
        print(f"[Aviso] Usando prompts visuais determinísticos locais ({exc}).")


def _partition_chapter_words_into_scenes(
    words: list[WordTiming],
    chapter_start: float,
    chapter_end: float,
    chapter_fallback_text: str,
) -> list[tuple[float, float, str, list[WordTiming]]]:
    """Divide a duração do capítulo em cenas de 8–12s sincronizadas com os limites de frases/palavras."""
    chap_dur = max(2.0, chapter_end - chapter_start)
    if chap_dur <= LONG_SCENE_MAX_SEC + 1.0:
        return [(chapter_start, chapter_end, chapter_fallback_text.strip(), words)]

    ideal_scene_sec = (LONG_SCENE_MIN_SEC + LONG_SCENE_MAX_SEC) * 0.5
    target_count = max(2, int(round(chap_dur / ideal_scene_sec)))
    avg_dur = chap_dur / target_count
    if avg_dur < LONG_SCENE_MIN_SEC:
        target_count = max(1, int(chap_dur // LONG_SCENE_MIN_SEC))
    elif avg_dur > LONG_SCENE_MAX_SEC:
        target_count = max(1, int((chap_dur + LONG_SCENE_MAX_SEC - 0.1) // LONG_SCENE_MAX_SEC))

    # Se não houver timestamps de palavras, divide uniformemente
    if not words:
        raw_tokens = chapter_fallback_text.split()
        per = max(1, len(raw_tokens) // target_count)
        step_dur = chap_dur / target_count
        out: list[tuple[float, float, str, list[WordTiming]]] = []
        for i in range(target_count):
            s_t = chapter_start + i * step_dur
            e_t = chapter_end if i == target_count - 1 else chapter_start + (i + 1) * step_dur
            chunk_toks = raw_tokens[i * per :] if i == target_count - 1 else raw_tokens[i * per : (i + 1) * per]
            out.append((round(s_t, 3), round(e_t, 3), " ".join(chunk_toks).strip(), []))
        return out

    ideal_dur = chap_dur / target_count
    results: list[tuple[float, float, str, list[WordTiming]]] = []
    cur_words: list[WordTiming] = []
    cur_start = chapter_start

    for idx, wt in enumerate(words):
        cur_words.append(wt)
        elapsed = wt.end_sec - cur_start
        remaining_time = chapter_end - wt.end_sec
        remaining_slots = target_count - len(results) - 1

        if remaining_slots <= 0:
            continue

        ends_sentence = wt.word.endswith((".", "!", "?", "…"))
        ends_clause = wt.word.endswith((",", ";", ":"))

        should_cut = False
        if elapsed >= ideal_dur * 0.85 and ends_sentence and remaining_time >= LONG_SCENE_MIN_SEC * 0.85:
            should_cut = True
        elif elapsed >= ideal_dur * 0.96 and ends_clause and remaining_time >= LONG_SCENE_MIN_SEC * 0.85:
            should_cut = True
        elif elapsed >= min(LONG_SCENE_MAX_SEC - 0.3, ideal_dur * 1.15) and remaining_time >= LONG_SCENE_MIN_SEC * 0.85:
            should_cut = True

        if should_cut:
            next_start = words[idx + 1].start_sec if idx + 1 < len(words) else wt.end_sec
            cut_time = round(min(chapter_end, (wt.end_sec + next_start) * 0.5), 3)
            # Evita cenas curtas demais antes do próximo ponto de corte
            min_cut_dur = max(4.0, LONG_SCENE_MIN_SEC * 0.75)
            if cut_time - cur_start >= min_cut_dur:
                results.append((round(cur_start, 3), cut_time, " ".join(w.word for w in cur_words), cur_words))
                cur_words = []
                cur_start = cut_time

    if cur_words or not results:
        results.append(
            (
                round(cur_start, 3),
                round(chapter_end, 3),
                " ".join(w.word for w in cur_words).strip() or chapter_fallback_text.strip(),
                cur_words,
            )
        )
    else:
        # Anexa possível resíduo temporal na última cena
        prev_s, _, prev_txt, prev_w = results[-1]
        results[-1] = (prev_s, round(chapter_end, 3), prev_txt, prev_w)

    return results


def _map_sfx_cues(words: list[WordTiming], scene_start: float, scene_dur: float) -> list[SfxCue]:
    """Mapeia efeitos sonoros com `offset_sec` relativo ao início da cena, disparando 0.5s antes da ação."""
    cues: list[SfxCue] = []
    last_offset = -10.0
    for wt in words:
        clean_token = re.sub(r"[^\wÀ-ÿ-]", "", wt.word.lower())
        if not clean_token:
            continue
        for sfx_type, pat in _SFX_KEYWORD_RULES:
            if pat.search(clean_token):
                action_rel = max(0.0, round(wt.start_sec - scene_start, 3))
                pre_offset = round(max(0.0, action_rel - LONG_SFX_PRE_OFFSET_SEC), 3)
                if pre_offset < scene_dur - 0.15 and (pre_offset - last_offset) >= 3.2:
                    cues.append(
                        SfxCue(
                            type=sfx_type,
                            cue_text=wt.word,
                            action_offset_sec=action_rel,
                            offset_sec=pre_offset,
                        )
                    )
                    last_offset = pre_offset
                break
        if len(cues) >= 2:
            break
    return cues


def _compute_tension_score(
    narration: str,
    sfx: list[SfxCue],
    chapter_role: str,
    duration_sec: float,
) -> float:
    """Pontua o nível de tensão/gancho viral da cena para selecionar os 3 cortes de Shorts."""
    if chapter_role == "cta":
        return 0.1

    high_tension_re = re.compile(
        r"(sussurr|vulto|sombra|batida|grit|corri|sangue|queimad|espelho|tranc|ferrolho|desaparec|"
        r"estática|olhos|atrás|impossível|pânico|silêncio|madrugada|3h|três da|acabara de ser)",
        re.IGNORECASE,
    )
    hits = len(high_tension_re.findall(narration))
    pauses = narration.count("...") + narration.count("!") + narration.count("?")
    sfx_bonus = sum(1.8 if c.type in ("stinger", "heartbeat", "knock", "whisper") else 1.0 for c in sfx)
    role_bonus = {"cold_open": 4.0, "act_3": 3.2, "act_2": 2.4, "act_1": 1.6}.get(chapter_role, 1.0)
    dur_bonus = 1.0 if 7.5 <= duration_sec <= 13.0 else 0.3
    return round(hits * 2.2 + pauses * 0.9 + sfx_bonus + role_bonus + dur_bonus, 3)


def _select_top_short_hooks(scenes: list[LongSceneSpec], count: int = 3) -> list[ShortHookRef]:
    """Seleciona exatamente 3 cenas não adjacentes de maior tensão e marca `is_short_hook=True`."""
    if not scenes:
        return []

    ranked = sorted(scenes, key=lambda s: (s.tension_score, -s.scene_id), reverse=True)
    chosen: list[LongSceneSpec] = []
    used_chapters: set[int] = set()

    # Primeira passada: prioriza diversidade de capítulos e evita cenas adjacentes
    for cand in ranked:
        if cand.chapter_index == 4:
            continue
        if any(abs(cand.scene_id - sel.scene_id) <= 1 for sel in chosen):
            continue
        if cand.chapter_index not in used_chapters or len(chosen) >= 2:
            chosen.append(cand)
            used_chapters.add(cand.chapter_index)
        if len(chosen) == count:
            break

    # Segunda passada (para vídeos curtos de teste ou poucos capítulos): completa até `count`
    if len(chosen) < min(count, len(scenes)):
        for cand in ranked:
            if cand in chosen:
                continue
            chosen.append(cand)
            if len(chosen) == min(count, len(scenes)):
                break

    chosen_ids = {c.scene_id for c in chosen}
    refs: list[ShortHookRef] = []
    for sc in scenes:
        if sc.scene_id in chosen_ids:
            sc.is_short_hook = True
            refs.append(
                ShortHookRef(
                    scene_id=sc.scene_id,
                    chapter_index=sc.chapter_index,
                    start_sec=sc.start_sec,
                    end_sec=sc.end_sec,
                    duration_sec=sc.duration_sec,
                    tension_score=sc.tension_score,
                    narration=sc.narration,
                    visual_prompt=sc.visual_prompt,
                )
            )
        else:
            sc.is_short_hook = False
    return refs


def build_manifest_from_audio(
    draft: LongDraftScript,
    narration: LongNarrationResult,
    work_dir: Path,
    channel_key: str = "terror",
    burn_subtitles: bool = True,
    enrich_prompts_with_gemini: bool = True,
    visual_style: str = "lowpoly3d",
    horror_theme: str = "",
) -> ProjectManifest:
    """Constrói, valida e salva `project_manifest.json` a partir das durações exatas do áudio narrado."""
    profile = get_channel(channel_key)
    style_prefix = profile.long_style_prefix or LONG_HORROR_STYLE_PREFIX
    full_draft_text = "\n".join(c.narration_text for c in draft.chapters)
    resolved_theme = (
        horror_theme
        if horror_theme in ("skinwalker", "assombracao")
        else (detect_horror_theme("", full_draft_text) if channel_key == "terror" else "")
    )

    from src.story_adapter import _build_protagonist_profile, _detect_story_gender

    detected_gender = _detect_story_gender("", full_draft_text) or "male"
    prot_profile = _build_protagonist_profile(detected_gender, full_draft_text.lower(), "")

    chapters_spec: list[ChapterSpec] = []
    scenes_spec: list[LongSceneSpec] = []
    metas_3d: list[dict[str, Any]] = []
    raw_scene_rows: list[tuple[Any, float, float, str, list]] = []

    for ch_draft, ch_meta in zip(draft.chapters, narration.chapters_meta):
        chapters_spec.append(
            ChapterSpec(
                chapter_index=ch_meta.chapter_index,
                chapter_id=ch_meta.chapter_id,
                title=ch_meta.title,
                role=ch_meta.role,
                ambient_profile=ch_meta.ambient_profile,
                narration_text=ch_draft.narration_text,
                word_count=ch_meta.word_count,
                start_sec=ch_meta.start_sec,
                end_sec=ch_meta.end_sec,
                duration_sec=ch_meta.duration_sec,
                chunks=ch_meta.chunks,
            )
        )

        segments = _partition_chapter_words_into_scenes(
            words=ch_meta.words,
            chapter_start=ch_meta.start_sec,
            chapter_end=ch_meta.end_sec,
            chapter_fallback_text=ch_draft.narration_text,
        )
        for seg_start, seg_end, seg_text, seg_words in segments:
            raw_scene_rows.append((ch_meta, seg_start, seg_end, _sanitize_narration_text(seg_text), seg_words))

    gemini_plan = plan_visual_storyboard_with_gemini(
        scenes=[row[3] for row in raw_scene_rows],
        horror_theme=resolved_theme,
        protagonist_profile=prot_profile,
    )

    total_long_scenes = len(raw_scene_rows)
    chapter_texts_map = {ch.chapter_index: ch.narration_text for ch in draft.chapters}
    prev_env = ""
    prev_action = ""
    prev_shot = ""
    prev_location = ""
    prev_motion = ""
    for scene_counter, (ch_meta, seg_start, seg_end, seg_text, seg_words) in enumerate(raw_scene_rows, start=1):
        seg_dur = round(max(1.0, seg_end - seg_start), 3)
        sfx_cues = _map_sfx_cues(seg_words, seg_start, seg_dur)
        v_prompt = _build_scene_visual_prompt(
            narration=seg_text,
            scene_id=scene_counter,
            chapter_role=ch_meta.role,
            style_prefix=style_prefix,
            chapter_text=chapter_texts_map.get(ch_meta.chapter_index, ""),
        )
        t_score = _compute_tension_score(
            narration=seg_text,
            sfx=sfx_cues,
            chapter_role=ch_meta.role,
            duration_sec=seg_dur,
        )
        motion = _choose_long_camera_motion(
            scene_counter,
            prev_motion=prev_motion,
            tension_score=t_score,
            chapter_role=ch_meta.role,
        )
        prev_motion = motion
        g_cfg = (
            gemini_plan[scene_counter - 1]
            if (gemini_plan and scene_counter - 1 < len(gemini_plan) and isinstance(gemini_plan[scene_counter - 1], dict))
            else None
        )
        meta_3d = plan_3d_scene_metadata(
            narration=seg_text,
            channel_key=channel_key,
            scene_idx=scene_counter,
            total_scenes=total_long_scenes,
            chapter_role=ch_meta.role,
            prev_env=prev_env,
            prev_action=prev_action,
            prev_shot=prev_shot,
            prev_location=prev_location,
            shot_config=g_cfg,
            horror_theme=resolved_theme,
            protagonist_profile=prot_profile,
        )
        prev_env = str(meta_3d["environment_type"])
        prev_action = str(meta_3d["camera_action"])
        prev_shot = str(meta_3d.get("camera_shot", ""))
        prev_location = str(meta_3d.get("location_context", ""))
        metas_3d.append(meta_3d)
        scenes_spec.append(
            LongSceneSpec(
                scene_id=scene_counter,
                chapter_index=ch_meta.chapter_index,
                start_sec=seg_start,
                end_sec=seg_end,
                duration_sec=seg_dur,
                narration=seg_text,
                visual_prompt=v_prompt,
                camera_motion=motion,
                sfx=sfx_cues,
                tension_score=t_score,
                is_short_hook=False,
                image_path=f"scenes/scene_{scene_counter:03d}.png",
                environment_type=str(meta_3d["environment_type"]),
                location_context=str(meta_3d["location_context"]),
                character_outfit=str(meta_3d["character_outfit"]),
                camera_action=str(meta_3d["camera_action"]),
                camera_shot=str(meta_3d["camera_shot"]),
                lighting_mood=str(meta_3d["lighting_mood"]),
                entity=str(meta_3d["entity"]),
                camera_mode=str(meta_3d["camera_mode"]),
                focus_prop=str(meta_3d.get("focus_prop", "")),
                required_props=list(meta_3d.get("required_props", [])),
                prop_action=str(meta_3d.get("prop_action", "")),
                has_backpack=bool(meta_3d.get("has_backpack", False)),
                has_exit_sign=bool(meta_3d.get("has_exit_sign", False)),
                npc_count=int(meta_3d.get("npc_count", 0) or 0),
                group_mode=bool(meta_3d.get("group_mode", False)),
                scene_template=str(meta_3d.get("scene_template", "")),
                characters=list(meta_3d.get("characters", [])),
            )
        )

    metas_3d = enforce_min_character_presence(
        metas_3d,
        horror_theme=resolved_theme,
        channel_key=channel_key,
        min_ratio=0.70,
        protagonist_profile=prot_profile,
    )
    metas_3d = validate_scene_cohesion(
        metas_3d,
        narrations=[sc.narration for sc in scenes_spec],
        auto_fix=True,
    )
    synthesize_missing_assets_for_scenes(scenes_spec, directives=metas_3d)
    metas_3d = validate_scene_cohesion(
        metas_3d,
        narrations=[sc.narration for sc in scenes_spec],
        auto_fix=True,
    )
    for sc, m3d in zip(scenes_spec, metas_3d):
        sc.environment_type = str(m3d["environment_type"])
        sc.location_context = str(m3d["location_context"])
        sc.character_outfit = str(m3d["character_outfit"])
        sc.camera_shot = str(m3d["camera_shot"])
        sc.camera_mode = str(m3d["camera_mode"])
        sc.lighting_mood = str(m3d["lighting_mood"])
        sc.entity = str(m3d.get("entity", sc.entity))
        sc.focus_prop = str(m3d.get("focus_prop", ""))
        sc.required_props = list(m3d.get("required_props", []))
        sc.prop_action = str(m3d.get("prop_action", ""))
        sc.has_backpack = bool(m3d.get("has_backpack", False))
        sc.has_exit_sign = bool(m3d.get("has_exit_sign", False))
        sc.npc_count = int(m3d.get("npc_count", 0) or 0)
        sc.group_mode = bool(m3d.get("group_mode", False))
        sc.scene_template = str(m3d.get("scene_template", ""))
        sc.characters = list(m3d.get("characters", []))

    if enrich_prompts_with_gemini and GEMINI_API_KEY:
        _maybe_enrich_visual_prompts_with_gemini(
            scenes_spec,
            style_prefix=style_prefix,
            chapter_texts=chapter_texts_map,
        )

    short_hooks = _select_top_short_hooks(scenes_spec, count=3)

    manifest = ProjectManifest(
        story_id=draft.story_id,
        title=draft.title,
        video_config=VideoConfig(
            mode="long",
            aspect_ratio="16:9",
            width=LONG_VIDEO_WIDTH,
            height=LONG_VIDEO_HEIGHT,
            fps=LONG_VIDEO_FPS,
            channel_key=channel_key,
            channel_name=profile.display_name,
            tts_provider=narration.provider_used,
            voice=narration.voice_used,
            target_lufs=LONG_VOICE_TARGET_LUFS,
            ambient_db=LONG_AMBIENT_DB,
            crossfade_sec=LONG_CROSSFADE_SEC,
            style_prefix=style_prefix,
            visual_style=visual_style,
            burn_subtitles=burn_subtitles,
            total_words=draft.total_words(),
            total_duration_sec=narration.total_duration,
            youtube_title=draft.youtube_title,
            caption_text=draft.caption_text,
            hashtags=draft.hashtags,
        ),
        chapters=chapters_spec,
        scenes=scenes_spec,
        short_hooks=short_hooks,
        protagonist_profile=prot_profile,
    )
    manifest.validate()
    manifest.save(work_dir / "project_manifest.json")
    return manifest
