"""Adapta uma história do Reddit em roteiro curto 100% PT-BR com arco narrativo completo (início, tensão e clímax)."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
import requests

from src.channels import get_channel
from src.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    STORIES_DIR,
)
from src.reddit_fetcher import RedditStory, has_visual_stageable_action


@dataclass
class StoryFacts:
    """Etapa 1 do reconto: fatos objetivos extraídos do post sem ruído de fórum."""

    protagonist_gender: str
    protagonist_role: str
    main_location: str
    secondary_characters: list[str]
    chronological_events: list[str]
    climax: str
    horror_theme: str
    hook_seed: str
    visually_stageable: bool = True
    visual_filter_reason: str = "visual_action"


@dataclass
class SceneSpec:
    index: int
    narration: str
    lego_prompt: str
    shot_config: dict | None = None


@dataclass
class AdaptedScript:
    story_id: str
    subreddit: str
    author: str
    upvotes_display: str
    comments_display: str
    hook_title_pt: str
    protagonist_lego: str
    scenes: list[SceneSpec]
    youtube_title: str
    caption_text: str
    hashtags: list[str]
    protagonist_gender: str = ""
    horror_theme: str = ""
    protagonist_profile: dict = field(default_factory=dict)

    @property
    def title(self) -> str:
        """Alias seguro de título para compatibilidade em todo o pipeline."""
        return self.hook_title_pt

    def full_narration(self) -> str:
        parts = [self.hook_title_pt.strip()]
        parts.extend(s.narration.strip() for s in self.scenes if s.narration.strip())
        return " ".join(parts)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AdaptedScript":
        scenes = [SceneSpec(**s) for s in data["scenes"]]
        copy_data = dict(data)
        copy_data["scenes"] = scenes
        copy_data["protagonist_profile"] = dict(data.get("protagonist_profile") or {})
        return cls(**copy_data)


def _format_count(num: int) -> str:
    if num >= 1000:
        return f"{num / 1000:.1f}k"
    return str(max(num, 120))


_EN_STOPWORDS = {
    "the", "and", "was", "were", "that", "with", "this", "have", "had", "from",
    "they", "when", "went", "my", "me", "you", "your", "his", "her", "their", "there",
    "he", "she", "we", "it", "is", "are", "am", "on", "in", "at", "of", "to", "for",
    "by", "out", "up", "off", "not", "so", "but", "if", "just", "what", "who", "where",
    "why", "how", "about", "would", "could", "should", "didn", "don", "doesn", "wasn",
    "into", "after", "before", "around", "house", "door", "room", "bedroom", "window",
    "couch", "apartment", "night", "morning", "started", "said", "told", "asked",
    "creepy", "scary", "stranger", "guy", "man", "woman", "someone", "somebody",
    "friend", "work", "sleep", "heard", "saw", "woke", "home",
}

_PT_STOPWORDS = {
    "que", "não", "nao", "para", "uma", "com", "mais", "meu", "minha", "estava",
    "quando", "então", "entao", "casa", "porta", "foi", "ele", "ela", "isso",
    "como", "mas", "dos", "das", "pela", "pelo", "muito", "depois", "noite",
}


def _is_mostly_english(text: str) -> bool:
    tokens = re.findall(r"[a-zA-ZÀ-ÿ']+", text.lower())
    if not tokens:
        return False
    en_hits = sum(1 for t in tokens if t in _EN_STOPWORDS)
    pt_hits = sum(1 for t in tokens if t in _PT_STOPWORDS)
    if len(tokens) <= 8:
        # Títulos curtos: verifica palavras inglesas típicas e ausência de acentos/termos PT
        has_pt_chars = bool(re.search(r"[ãõçáéíóúâêôà]", text.lower()))
        if en_hits >= 1 and pt_hits == 0 and not has_pt_chars:
            return True
    return en_hits > pt_hits and en_hits >= 2


_EMOJI_RE = re.compile(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]+")


_REDDIT_INLINE_NOISE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # "Postagem cruzada de r/Ghosts", "Crossposted from r/Paranormal", "X-post from r/..."
    (
        re.compile(
            r"(?:^|(?<=\s)|(?<=[.!?]\s))(?:postagem\s+cruzada\s+de|cross[\s-]?post(?:ed|ado|agem)?\s+(?:de|from)|"
            r"originalmente\s+postado\s+(?:em|no)|originally\s+posted\s+(?:in|on)|re[\s-]?post(?:ado)?\s+de)\s+"
            r"(?:https?://\S+|r/\w+)[\s.,;:—–-]*",
            re.IGNORECASE,
        ),
        "",
    ),
    # "Edit to add:", "Edite para adicionar:", "Edit:", "Update:", "Atualização:", "TL;DR:", "Nota do autor:", "ETA:", "P.S.:"
    (
        re.compile(
            r"(?:^|\n|\s)\[?\s*(?:edite\s+para\s+adicionar\s*:?|edit\s+to\s+add\s*:?|"
            r"edite\s*:|edit\s*:|eta\s*:|update\s*:|atualiza[çc][ãa]o\s*:|edi[çc][ãa]o\s*:|"
            r"tl\s*;?\s*dr\s*:|disclaimer\s*:|p\.?s\.?\s*:|"
            r"nota\s+do\s+autor\s*:|author'?s?\s+note\s*:|trigger\s+warning\s*:)\s*\]?",
            re.IGNORECASE,
        ),
        " ",
    ),
    # Prefixos soltos "r/Ghosts -" ou "r/nosleep:" ou "[Update]"
    (
        re.compile(r"(?:^|(?<=\s))(?:r|u)/[A-Za-z0-9_-]+\s*[:—–-]?\s*", re.IGNORECASE),
        "",
    ),
    (
        re.compile(r"\[[^\]]{1,40}\]"),
        " ",
    ),
)


def _strip_reddit_forum_noise(text: str) -> str:
    """Remove metadados de Reddit ('Postagem cruzada de r/...', 'Edit:', 'Update:', 'TL;DR:') do texto."""
    out = text or ""
    for _ in range(3):
        prev = out
        for pat, repl in _REDDIT_INLINE_NOISE_PATTERNS:
            out = pat.sub(repl, out)
        out = re.sub(r"\s{2,}", " ", out)
        out = re.sub(r"^[\s.,;:—–-]+", "", out).strip()
        if out == prev:
            break
    return out


_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•▪▫–—]+|\d{1,2}[.)])\s+(.+)$")
_LIST_INTRO_RE = re.compile(
    r"^\s*(?:(?:here(?:'s| is) a list of|a few things|things that happened|events?:)|"
    r"(?:aqui est[áa] uma lista|algumas coisas que aconteceram|eventos?:|fatos?:|"
    r"o que aconteceu comigo|lista de acontecimentos))\s*[:\-–—]?\s*$",
    re.IGNORECASE,
)
_SLASH_PAIR_FIXES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(m[ãa]e|mom|mother)\s*/\s*(pai|dad|father)\b", re.I), r"\1 e \2"),
    (re.compile(r"\b(pai|dad|father)\s*/\s*(m[ãa]e|mom|mother)\b", re.I), r"\1 e \2"),
    (re.compile(r"\b(ele|he)\s*/\s*(ela|she)\b", re.I), r"\1 ou \2"),
    (re.compile(r"\b(ela|she)\s*/\s*(ele|he)\b", re.I), r"\1 ou \2"),
    (re.compile(r"\b(dia|day)\s*/\s*(noite|night)\b", re.I), r"\1 e \2"),
    (re.compile(r"\b(sim|yes)\s*/\s*(n[ãa]o|no)\b", re.I), r"\1 ou \2"),
    (re.compile(r"\b(e)\s*/\s*(ou)\b", re.I), r"\1 \2"),
    (re.compile(r"\b(and)\s*/\s*(or)\b", re.I), r"\1 \2"),
)


def _convert_bullet_list_to_narrative(text: str) -> str:
    """Converte listas em tópicos/números em narrativa contínua e conectada para TTS fluido."""
    raw_lines = (text or "").splitlines()
    if len(raw_lines) < 2:
        return text or ""

    non_empty = [ln for ln in raw_lines if ln.strip()]
    bullet_hits = sum(1 for ln in non_empty if _BULLET_LINE_RE.match(ln))
    if bullet_hits < 2:
        return text or ""

    connectors = (
        "A primeira coisa estranha aconteceu quando ",
        "Poucos dias depois, ",
        "Em outra noite, ",
        "Mais tarde, ",
        "E o pior veio naquela madrugada: ",
    )

    prose_blocks: list[str] = []
    list_idx = 0
    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        if _LIST_INTRO_RE.match(s):
            continue
        m = _BULLET_LINE_RE.match(s)
        if m:
            item = m.group(1).strip()
            item = re.sub(r"^[.,;:—–-]+\s*", "", item)
            if not item:
                continue
            if item[-1] not in ".!?":
                item += "."
            conn = connectors[min(list_idx, len(connectors) - 1)]
            # Evita "A primeira coisa... A primeira..." se o item já começar com transição temporal
            if re.match(r"^(?:naquela|poucos|depois|quando|a primeira|em outra|então|mais tarde)\b", item, re.I):
                prose_blocks.append(item[0].upper() + item[1:])
            else:
                is_acronym = len(item) >= 2 and item[:2].isalpha() and item[:2].isupper()
                first_char = item[0] if is_acronym else item[0].lower()
                prose_blocks.append(conn + first_char + item[1:])
            list_idx += 1
        else:
            if s[-1] not in ".!?":
                s += "."
            prose_blocks.append(s)

    return " ".join(prose_blocks).strip()


def _sanitize_narration_text(text: str) -> str:
    """Sanitiza texto pré-TTS: remove ruído do Reddit, markdown, barras (/ e \\), bullets e normaliza pontuação."""
    out = _strip_reddit_forum_noise(_EMOJI_RE.sub("", text or ""))
    # Converte links markdown [label](url) -> label e remove URLs puras
    out = re.sub(r"\[([^\]]+)\]\((?:https?://|/)[^)]+\)", r"\1", out)
    out = re.sub(r"https?://\S+", "", out)
    # Remove formatações markdown e bullets no início de linha
    out = re.sub(r"(?m)^\s*(?:[-*•▪▫]+|\d{1,2}[.)])\s+", "", out)
    out = re.sub(r"(?m)^\s*[>#]+\s*", "", out)
    out = re.sub(r"[*_`~|{}]+", "", out)
    # Remove escapes literais de quebra de linha ("\\n", "\\r", "\\t"), contra-barras e separadores ("----")
    out = re.sub(r"\\[nrt]", " ", out)
    out = out.replace("\\", " ")
    out = re.sub(r"[-_=]{3,}", " ", out)
    # Substitui barras "/" para o TTS nunca ler "barra" ou "contra a barra"
    for pat, repl in _SLASH_PAIR_FIXES:
        out = pat.sub(repl, out)
    out = re.sub(r"([A-Za-zÀ-ÿ0-9]+)\s*/\s*([A-Za-zÀ-ÿ0-9]+)", r"\1 ou \2", out)
    out = out.replace("/", " ")
    out = re.sub(r"[ \t\r\n]+", " ", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"\.{2,}", "...", out)
    return out.strip()


def _preprocess_english_slang(text: str) -> str:
    """Expande gírias e falsos cognatos de terror em inglês antes da tradução para soar natural em PT-BR."""
    replacements = [
        (r"\bAITA\b", "Am I the jerk"),
        (r"\bWIBTA\b", "Would I be wrong"),
        (r"\bTIFU\b", "Today I messed up"),
        (r"\bNGL\b", "honestly"),
        (r"\bTBH\b", "to be honest"),
        (r"\bIMO\b", "in my opinion"),
        (r"\bIMHO\b", "in my honest opinion"),
        (r"\bIDK\b", "I do not know"),
        (r"\bIIRC\b", "if I recall correctly"),
        (r"\bMIL\b", "mother-in-law"),
        (r"\bFIL\b", "father-in-law"),
        (r"\bSIL\b", "sister-in-law"),
        (r"\bBIL\b", "brother-in-law"),
        (r"\bBF\b", "boyfriend"),
        (r"\bGF\b", "girlfriend"),
        (r"\bhangouts\b", "outings with friends"),
        (r"\bhangout\b", "outing with friends"),
        (r"\b(\d{1,2})\s*ish\s*(AM|PM|am|pm)\b", r"around \1 \2"),
        (r"\bbro{2,}\b", "cara"),
        # Falsos cognatos britânicos/americanos em contos de terror
        (r"\b(took|grabbed|held|shone|shine|switched on|turned on)\s+(the|my|a)\s+torch\b", r"\1 \2 flashlight"),
        (r"\bwith\s+(a|my|the)\s+torch\b", r"with \1 flashlight"),
        (r"\bbold\s+slide\s+shut\b", "heavy door bolt lock shut"),
        (r"\bbolt\s+slide\s+shut\b", "heavy door bolt lock shut"),
        (r"\bdeadbolt\s+slide\s+shut\b", "heavy door bolt lock shut"),
        (r"\bsettling\s+of\s+an?\s+old\s+house\b", "creaking structure of an old house"),
        (r"\bhouse\s+settling\b", "old house creaking"),
        (r"\bpiano-forte\b", "piano"),
        (r"\blost\s+my\s+shit\b", "panicked completely"),
        (r"\bfreaked\s+me\s+out\b", "terrified me"),
        (r"\btartan\s+flask\s+of\s+tea\b", "plaid thermos of tea"),
        (r"\bflask\s+lid\b", "thermos lid"),
        (r"\bburrs\s+stuck\b", "thorny weeds stuck"),
        (r"\boffered\s+(her|him|me|us)\s+a\s+bargain\b", r"offered \1 a deal"),
        # Termos de Skinwalker, criaturas miméticas e assombrações + prevenção de erro ARG->Argentina
        (r"\b(?:edit\s+to\s+add|eta|edit|update)\s*:\s*", ""),
        (r"\bwatching\s+an\s+arg\b", "watching an internet mystery video"),
        (r"\bARG\b", "online internet mystery"),
        (r"\bskin\s*walker\b", "skinwalker"),
        (r"\bshadow\s+(?:figure|person)\b", "dark silhouette"),
        (r"\bbackwoods\b", "deep dark forest"),
        (r"\bnight\s+shift\b", "late night work shift"),
        (r"\bwhistling\s+in\s+the\s+woods\b", "eerie whistling coming from the forest"),
        (r"\bdeadbolt\b", "heavy iron door lock"),
    ]
    out = text
    for pat, repl in replacements:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return out


def _polish_pt_br_idioms(text: str) -> str:
    """Corrige traduções literais conhecidas para Português do Brasil natural de suspense/terror."""
    fixes = [
        (r"\bpeguei a tocha\b", "peguei a lanterna"),
        (r"\bcom uma tocha\b", "com uma lanterna"),
        (r"\ba luz da tocha\b", "a luz da lanterna"),
        (r"\bousado slide fechar\b", "ferrolho pesado da porta se trancar"),
        (r"\bslide fechar\b", "ferrolho se trancar"),
        (r"\breforma de uma casa antiga\b", "madeira de uma casa antiga cedendo"),
        (r"\bpiano[\s-]+forte\b", "piano"),
        (r"\brufiões\b", "pestinhas"),
        (r"\bEOB\b", "eu sou o babaca"),
        (r"\bNEOB\b", "não sou o babaca"),
        (r"\bfrasco de chá xadrez\b", "garrafa térmica xadrez de chá"),
        (r"\btampa do frasco\b", "tampa da garrafa térmica"),
        (r"\brebarbas presas\b", "carrapatos do mato presos"),
        (r"\bsobre eles\b", "sobre elas"),
        (r"\bolhar morto\b", "olhar sério e frio"),
        (r"\bpreciso divulgá-lo\b", "preciso desabafar"),
        (r"\buma pechincha\b", "um acordo"),
        # Adaptação natural de Skinwalkers, mimics e terror paranormal + remoção de traducionês
        (r"\bcaminhante\s+de\s+pele\b|\bandador\s+de\s+pele\b|\bandarilho\s+de\s+pele\b", "skinwalker"),
        (r"\b(?:um|o)\s+mímico\b", "uma criatura imitadora"),
        (r"\bmímico\b", "criatura imitadora"),
        (r"\brastejador\b", "criatura pálida"),
        (r"\bfigura\s+de\s+sombra\b|\bpessoa\s+sombra\b", "vulto sombrio"),
        (r"\bturno\s+da\s+noite\b", "turno da madrugada"),
        (r"\bmeu\s+agora\s+marido\b", "meu marido"),
        (r"\bminha\s+agora\s+esposa\b", "minha esposa"),
        (r"\bmeu\s+então\s+namorado\b", "meu namorado na época"),
        (r"\bminha\s+então\s+namorada\b", "minha namorada na época"),
        (r"\b(?:v[áa]rios|alguns|sete|dez|dois|tr[êe]s|\w+)\s+estados\s+de\s+dist[âa]ncia\b", "muito longe dali"),
        (r"\ba\s+cerca\s+de\s+muito\s+longe\b", "bem longe"),
        (r"\bcontra\s+a\s+barra\b|\bcontra-barra\b", "ou"),
        (r"\b(?:[ée]\s+)?importante\s+(?:observar|notar|lembrar|mencionar)\s+(?:isso\s+)?(?:por\s+causa\s+de|devido\s+a|para\s+entender)\s+eventos\s+posteriores[.,;:\s]*", ""),
        (r"\b(?:[ée]\s+)?importante\s+(?:observar|notar)\s+isso[.,;:\s]*", ""),
        (r"\bpara\s+(?:dar\s+)?(?:algum\s+|um\s+pouco\s+de\s+)?contexto\b[:,]?\s*|\bpara\s+contextualizar\b[:,]?\s*", ""),
        (r"\ba\s+atividade\s+est[áa]\s+aumentando\b\s*", "Os acontecimentos estranhos começaram a piorar aqui em casa. "),
        (r"\bpara\s+encurtar\s+uma\s+longa\s+hist[óo]ria\b[.,;:\s]*|\blonga\s+hist[óo]ria\s+curta\b[.,;:\s]*|\bresumindo\b(?:\s*\.\.\.|[,;:\s]*)", ""),
        (r"\b(?:edite|edit|update|atualiza[çc][ãa]o|cross[\s-]?post|tl\s*;?\s*dr)(?:\s+para\s+adicionar)?\s*:?\s*", ""),
        (r"\bARG\b", "mistério na internet"),
        (r"\bonline\s+internet\s+mystery\b", "mistério na internet"),
        (r"(\b(?:assistindo|vendo|sobre|era|tipo|de)\s+)(?:um|uma)\s+argentina\b", r"\1um mistério na internet"),
        (r"\b(?:muito\s+)?provavelmente\s+estou\s+esquecendo\s+alguma\s+coisa\b", ""),
        (r"\bdesculp[ae]\s+pela\s+formata[çc][ãa]o\b|\bestou\s+no\s+celular\b", ""),
        (r"\s*\(\s*\d{1,2}\s*[mfMF]\s*\)\s*", " "),
        (r"\s*\(\s*[mfMF]\s*\d{1,2}\s*\)\s*", " "),
    ]
    out = text
    for pat, repl in fixes:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    # Remove aspas órfãs no início de frase (ex: CORRA", ela sibilou -> "CORRA!", ela sibilou)
    out = re.sub(r'(^|\.\s+)([A-ZÀ-Ÿ][^"]{1,35})",', r'\1"\2",', out)
    out = re.sub(r"(^|[.!?]\s+)[,;:\-\s]+", r"\1", out)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def _sync_time_of_day_to_night(text: str) -> str:
    """Sincroniza horários diurnos/ensolarados para entardecer, noite ou madrugada (coerência com o motor 3D escuro)."""
    replacements = [
        (r"\b(?:1[0-2]|[6-9])\s*(?:horas?)?\s*da\s+manh[ãa](?:\s+com\s+(?:o\s+)?sol(?:\s+(?:forte|alto|brilhando))?)?", "tarde da noite"),
        (r"\b(?:por\s+volta\s+das\s+)?(?:1[0-2]|[6-9])h(?:00)?\s*(?:da\s+manh[ãa])?\b", "perto da meia-noite"),
        (r"\b(?:meio[\s-]dia|hora\s+do\s+almo[çc]o)\b", "perto da meia-noite"),
        (r"\b(?:com\s+(?:o\s+)?sol(?:\s+(?:forte|alto|brilhando|escaldante))?|sol\s+forte|dia\s+ensolarado|tarde\s+ensolarada|plena\s+luz\s+do\s+dia|luz\s+do\s+dia)\b", "sob o céu escuro da noite"),
        (r"\b(?:de\s+manh[ãa]\s+cedo|pela\s+manh[ãa]|naquela\s+manh[ãa]|numa\s+manh[ãa])\b", "naquela madrugada"),
        (r"\b(?:1[0-2]|[6-9])\s*(?:am|a\.m\.)(?:\s+in\s+bright\s+sunlight)?\b", "late at night"),
        (r"\b(?:noon|midday|broad\s+daylight|sunny\s+morning|bright\s+sun|bright\s+daylight)\b", "dead of night"),
    ]
    out = text or ""
    for pat, repl in replacements:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def extract_story_facts(story: RedditStory) -> StoryFacts:
    """Etapa 1 do reconto: extrai fatos objetivos e cronológicos descartando ruído de fórum."""
    clean_title = _sanitize_narration_text(story.title)
    clean_title = re.sub(r"\s*\(\s*\d{0,2}\s*[mfMF]\s*\d{0,2}\s*\)", "", clean_title).strip()
    clean_body = _sanitize_narration_text(_convert_bullet_list_to_narrative(story.selftext))
    clean_body = re.sub(r"\s*\(\s*\d{0,2}\s*[mfMF]\s*\d{0,2}\s*\)", "", clean_body).strip()

    low_all = f"{story.title}\n{story.selftext}\n{clean_body}".lower()
    gender = _detect_story_gender(f"{story.title} {story.selftext}", clean_body) or "male"

    if re.search(r"\b(?:floresta|acampamento|trilha|mata|woods|camping|trail|hiking|skinwalker)\b", low_all):
        main_loc = "floresta ou acampamento isolado"
        role = "explorador(a) noturno(a)"
    elif re.search(r"\b(?:estrada|rodovia|carro|dirigindo|highway|road|driving|truck)\b", low_all):
        main_loc = "estrada deserta à noite"
        role = "motorista solitário(a)"
    elif re.search(r"\b(?:turno|madrugada|vigia|segurança|hospital|night shift|security|guard)\b", low_all):
        main_loc = "turno da madrugada no trabalho"
        role = "vigia ou atendente noturno(a)"
    else:
        main_loc = "casa à noite"
        role = "morador(a) da casa"

    sec_chars: list[str] = []
    for cue_re, label in (
        (r"\b(?:husband|marido|esposa|wife|partner|namorad[oa]|boyfriend|girlfriend)\b", "companheiro(a)"),
        (r"\b(?:m[ãa]e|mom|mother|pai|dad|father|parents|pais)\b", "pais"),
        (r"\b(?:irm[ãa]o|irm[ãa]|brother|sister)\b", "irmão/irmã"),
        (r"\b(?:amigos?|friends?|colegas?|coworkers?|turma|grupo)\b", "amigos/colegas"),
        (r"\b(?:filh[oa]|crian[çc]a|son|daughter|kid|baby)\b", "criança"),
        (r"\b(?:dog|cachorro|cat|gato)\b", "animal de estimação"),
    ):
        if re.search(cue_re, low_all) and label not in sec_chars:
            sec_chars.append(label)

    raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", clean_body) if len(s.strip().split()) >= 4]
    raw_sents = _strip_reddit_meta_sentences(raw_sents)
    events = raw_sents[:10]
    climax = raw_sents[-2] if len(raw_sents) >= 2 else (raw_sents[-1] if raw_sents else clean_title)
    h_theme = detect_horror_theme(f"{story.title}\n{story.selftext}", clean_body, subreddit=story.subreddit)
    vis_ok, vis_reason, _ = has_visual_stageable_action(story.title, story.selftext)
    return StoryFacts(
        protagonist_gender=gender,
        protagonist_role=role,
        main_location=main_loc,
        secondary_characters=sec_chars,
        chronological_events=events,
        climax=climax,
        horror_theme=h_theme,
        hook_seed=clean_title,
        visually_stageable=vis_ok,
        visual_filter_reason=vis_reason,
    )


def is_visually_stageable(story: RedditStory, facts: StoryFacts | None = None) -> tuple[bool, str]:
    """Portão Visual-First da Etapa 1: garante eventos físicos encenáveis em 3D (descarta relatos só auditivos)."""
    st_facts = facts or extract_story_facts(story)
    if not st_facts.visually_stageable:
        return False, st_facts.visual_filter_reason
    return True, "visual_action"


def _build_protagonist_profile(gender: str, low_text: str, main_location: str) -> dict[str, str]:
    """Define perfil fixo do(a) protagonista no manifesto para consistência visual em todas as cenas."""
    is_fem = gender == "female"
    is_outdoor = any(k in main_location for k in ("floresta", "estrada", "acampamento")) or bool(
        re.search(r"\b(?:floresta|mata|acamp|barraca|estrada|trilha|rodovia)\b", low_text)
    )
    is_guard = bool(re.search(r"\b(?:guarita|vigia|vigilância|turno da madrugada|monitor|cftv)\b", low_text))
    if is_guard:
        char_type = "ranger_guard"
        outfit = "explorer_night"
    elif is_outdoor:
        char_type = "explorer_hiker"
        outfit = "explorer_night"
    else:
        char_type = "female_casual" if is_fem else "male_casual"
        outfit = "casual_home"
    return {
        "gender": "female" if is_fem else "male",
        "hair": "long" if is_fem else "short",
        "outfit": outfit,
        "character_type": char_type,
    }


def _polish_spoken_rhythm_pt_br(sentences: list[str], is_terror: bool = True) -> list[str]:
    """Quebra frases longas apenas em vírgulas/conjunções naturais (8–18 palavras) e insere pausas '...' antes de revelações."""
    out: list[str] = []
    reveal_re = re.compile(
        r"\b(?:vi|olhei|abriu|apareceu|estava\s+parad|vulto|olhos|espelho|janela|sof[áa]|porta|ma[çc]aneta)\b",
        re.I,
    )
    for sent in sentences:
        s = sent.strip()
        if not s:
            continue
        if len(s.split()) > 22:
            parts = [
                p.strip()
                for p in re.split(r"(?<=[;:])\s+|,\s+(?=[a-zA-ZÀ-Ÿ]{2,})", s)
                if p.strip()
            ]
            for p in parts:
                out.append((p[0].upper() + p[1:]) if p and p[0].islower() else p)
        else:
            out.append(s)

    if is_terror and len(out) >= 3:
        for i in range(1, len(out)):
            if reveal_re.search(out[i]) and not out[i - 1].endswith(("...", "!", "?")):
                out[i - 1] = out[i - 1].rstrip(".,;:") + "..."
    return out


def _split_for_translation(text: str, max_chars: int = 420) -> list[str]:
    """Divide textos longos em blocos seguros (<420 chars) preservando frases completas."""
    raw_parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if p.strip()]
    chunks: list[str] = []
    cur = ""
    for part in raw_parts:
        if len(part) > max_chars:
            # Sub-divide em vírgulas se a frase for enorme
            for sub in re.split(r"(?<=[,;:])\s+", part):
                sub = sub.strip()
                if not sub:
                    continue
                if len(cur) + len(sub) + 1 > max_chars and cur:
                    chunks.append(cur)
                    cur = sub
                else:
                    cur = f"{cur} {sub}".strip()
        elif len(cur) + len(part) + 1 > max_chars and cur:
            chunks.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        chunks.append(cur)
    return chunks or [text]


def _translate_chunk_pt_br(chunk: str, source_lang: str = "auto") -> str:
    """Traduz um trecho para PT-BR com 3 provedores em cascata (sem API key)."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }

    # Provedor 1: Google Translate Chrome Extension Endpoint via POST (alta estabilidade e PT-BR nativo)
    for sl in ([source_lang, "en"] if source_lang == "auto" else [source_lang]):
        try:
            r1 = requests.post(
                "https://clients5.google.com/translate_a/t",
                params={"client": "dict-chrome-ex", "sl": sl, "tl": "pt-BR"},
                data={"q": chunk},
                headers=headers,
                timeout=12,
            )
            if r1.status_code == 200:
                data = r1.json()
                if isinstance(data, list) and data:
                    first = data[0]
                    cand = ""
                    if isinstance(first, str) and first.strip():
                        cand = first.strip()
                    elif isinstance(first, list) and first and isinstance(first[0], str):
                        cand = "".join(seg[0] for seg in data if isinstance(seg, list) and seg).strip()
                    if cand and not _is_mostly_english(cand):
                        return cand
        except Exception:
            pass

    # Provedor 2: Google GTX via POST (tl=pt-BR)
    try:
        r2 = requests.post(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": source_lang, "tl": "pt-BR", "dt": "t"},
            data={"q": chunk},
            headers=headers,
            timeout=12,
        )
        if r2.status_code == 200:
            data = r2.json()
            translated = "".join(part[0] for part in data[0] if part and part[0]).strip()
            if translated and not _is_mostly_english(translated):
                return translated
    except Exception:
        pass

    # Provedor 3: MyMemory Translation API (en|pt-BR)
    try:
        r3 = requests.get(
            "https://api.mymemory.translated.net/get",
            params={"q": chunk[:480], "langpair": "en|pt-BR"},
            headers=headers,
            timeout=12,
        )
        if r3.status_code == 200:
            t_text = r3.json().get("responseData", {}).get("translatedText", "").strip()
            if t_text and "MYMEMORY WARNING" not in t_text.upper() and not _is_mostly_english(t_text):
                return t_text
    except Exception:
        pass

    return chunk


def _free_translate_to_pt(text: str) -> str:
    """Traduz qualquer texto para Português do Brasil (PT-BR) em blocos confiáveis e valida o idioma."""
    if not text.strip():
        return text
    raw_paras = re.split(r"\n+", text)
    clean_paras: list[str] = []
    for p in raw_paras:
        sp = _sanitize_narration_text(p)
        if not sp:
            continue
        if sp[-1] not in '.!?…:;"”\'':
            sp = f"{sp}."
        clean_paras.append(sp)
    normalized = " ".join(clean_paras) if clean_paras else _sanitize_narration_text(text)
    cleaned = _preprocess_english_slang(normalized)
    chunks = _split_for_translation(cleaned, max_chars=400)
    translated_parts: list[str] = []
    for idx, ch in enumerate(chunks):
        res = _translate_chunk_pt_br(ch)
        translated_parts.append(res)
        if idx < len(chunks) - 1:
            time.sleep(0.08)
    joined = " ".join(translated_parts).strip()
    return _sanitize_narration_text(_polish_pt_br_idioms(joined))


def _ensure_pt_br(text: str, force_translate: bool = False, allow_fallback: bool = True) -> str:
    """Garante 100% que o texto final está em Português do Brasil sem lançar Traceback offline."""
    out = text.strip()
    if not out:
        return out
    if force_translate or _is_mostly_english(out):
        try:
            out = _free_translate_to_pt(out)
        except Exception as exc:
            if not allow_fallback:
                raise
            print(f"[Aviso] Tradutor online falhou ({exc}); mantendo texto sanitizado local.")
    if _is_mostly_english(out):
        try:
            smaller = [_translate_chunk_pt_br(s) for s in _split_for_translation(out, max_chars=220)]
            out = " ".join(smaller).strip()
        except Exception:
            pass
    if _is_mostly_english(out):
        if allow_fallback:
            print("[Aviso] Tradutores online indisponíveis; mantendo texto sanitizado sem interromper o pipeline.")
            return _sanitize_narration_text(out)
        raise RuntimeError(
            "Falha ao traduzir história para PT-BR (todos os provedores indisponíveis no momento)."
        )
    return out


def _adapt_with_gemini(story: RedditStory, channel_key: str = "relatos") -> AdaptedScript:
    """Etapa 2 via LLM: reconta a história do zero em PT-BR falado a partir dos fatos extraídos."""
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry
    from src.story_director import SCENE_TEMPLATES, select_scene_template

    profile = get_channel(channel_key)
    facts = extract_story_facts(story)
    valid_templates = ", ".join(sorted(SCENE_TEMPLATES.keys()))

    if channel_key == "terror":
        tone_guide = (
            "REIMAGINE e REESCREVA essa história DO ZERO em primeira pessoa como um narrador brasileiro de terror "
            "contando um relato envolvente em voz alta para o canal Historinhas Assombradas (ElevenLabs). "
            "PROIBIDO traduzir frase por frase! Elimine 100% do traducionês ('É importante observar isso por causa de "
            "eventos posteriores', 'meu agora marido', 'sete estados de distância', 'Resumindo...', 'para dar contexto'). "
            "SINCRONIA DE HORÁRIO: situe SEMPRE a cena ao entardecer, à noite ou de madrugada (NUNCA narre sol forte ou 11h da manhã). "
            "Comece direto no conflito/gancho tenso nos primeiros 3 segundos, use frases curtas e visuais (8–16 palavras) "
            "com reticências '...' antes de revelações e termine com uma pergunta natural para comentários."
        )
    else:
        tone_guide = (
            "REIMAGINE e REESCREVA a história do zero em primeira pessoa em Português do Brasil falado natural e envolvente, "
            "conectando eventos em narrativa contínua sem traduzir literalmente."
        )

    system_instruction = (
        "Você é um roteirista e contador de histórias brasileiro especialista em áudio narrado (ElevenLabs / Shorts).\n"
        f"{tone_guide}\n"
        "PROIBIDO tradução literal palavra por palavra! NUNCA inclua barras (/ ou \\), marcadores de tópico (*, -), markdown, "
        "'ARG' (escreva 'mistério na internet'), nem marcas de fórum ('Crosspost', 'Postagem cruzada', 'Edit:', 'Edite:', 'Update:', 'TL;DR', 'r/...').\n"
        "Divida em 9 a 14 micro-cenas dinâmicas de 4 a 6 segundos (10 a 16 palavras por cena), cada uma pareada a um `scene_template` válido:\n"
        f"Templates válidos: {valid_templates}.\n"
        "Retorne APENAS JSON válido seguindo exatamente o schema."
    )

    facts_summary = (
        f"- Gênero/Papel: {facts.protagonist_gender or 'indefinido'} / {facts.protagonist_role}\n"
        f"- Local principal: {facts.main_location}\n"
        f"- Secundários: {', '.join(facts.secondary_characters) or 'ninguém'}\n"
        f"- Título-base: {facts.hook_seed}\n"
        f"- Fatos em ordem: {' | '.join(facts.chronological_events[:8])}\n"
        f"- Clímax: {facts.climax}"
    )

    prompt = f"""
Fatos estruturados (Etapa 1 — reconte do zero em PT-BR natural sem traduzir frase por frase):
{facts_summary}

Referência factual do caso (use apenas os fatos visuais; PROIBIDO traduzir literalmente ou citar Edit/Update/Crosspost/ARG):
{story.selftext[:2400]}

Regras obrigatórias do JSON de saída:
{{
  "hook_title_pt": "Gancho imediato de abertura em PT-BR (máx 12 palavras, já dentro do conflito)",
  "protagonist_lego": "Descrição física fixa em INGLÊS do protagonista",
  "scenes": [
    {{
      "index": 1,
      "narration": "Micro-beat falado em PT-BR (8 a 18 palavras, fluido, com '...' antes de revelação)",
      "scene_template": "um dos nomes exatos da lista de Templates válidos",
      "lego_prompt": "Descrição visual objetiva em INGLÊS da ação/objeto desta cena"
    }}
  ],
  "youtube_title": "Título em PT-BR de até 65 caracteres",
  "caption_text": "Legenda engajadora em PT-BR com pergunta ({profile.handle})",
  "hashtags": {json.dumps(profile.default_hashtags)}
}}
Crie entre 9 e 12 cenas curtas (4 a 6s cada). Nunca repita o gancho literal nem use listas com marcadores.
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
    hook_pt = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(_ensure_pt_br(parsed["hook_title_pt"].strip()))))
    scenes = []
    for idx, s in enumerate(parsed["scenes"], start=1):
        narr_pt = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(_ensure_pt_br(s["narration"].strip()))))
        req_tpl = str(s.get("scene_template", "") or "").strip()
        tpl_name = select_scene_template(narr_pt, requested_template=req_tpl, horror_theme=facts.horror_theme)
        full_prompt = f"{s['lego_prompt'].strip()}, {profile.lego_style_suffix}"
        scenes.append(
            SceneSpec(
                index=idx,
                narration=narr_pt,
                lego_prompt=full_prompt,
                shot_config={"scene_template": tpl_name},
            )
        )

    detected_gender = facts.protagonist_gender or _detect_story_gender(f"{story.title} {story.selftext}", hook_pt)
    prot_prof = _build_protagonist_profile(detected_gender, f"{hook_pt} {facts.main_location}".lower(), facts.main_location)
    yt_title = _sanitize_narration_text(_ensure_pt_br(parsed.get("youtube_title", hook_pt[:65])))
    return AdaptedScript(
        story_id=story.post_id,
        subreddit=story.subreddit,
        author=story.author,
        upvotes_display=_format_count(story.score),
        comments_display=_format_count(story.num_comments),
        hook_title_pt=hook_pt,
        protagonist_lego=parsed["protagonist_lego"].strip(),
        scenes=scenes,
        youtube_title=yt_title[:65],
        caption_text=parsed.get(
            "caption_text",
            f"O que você faria nessa situação? Comente! ({profile.handle})",
        ),
        hashtags=parsed.get("hashtags", profile.default_hashtags),
        protagonist_gender=detected_gender,
        protagonist_profile=prot_prof,
    )


_FEMALE_1P_ADJECTIVES = (
    ("frustrado", "frustrada"),
    ("esgotado", "esgotada"),
    ("cansado", "cansada"),
    ("exausto", "exausta"),
    ("assustado", "assustada"),
    ("apavorado", "apavorada"),
    ("aterrorizado", "aterrorizada"),
    ("chocado", "chocada"),
    ("paralisado", "paralisada"),
    ("sozinho", "sozinha"),
    ("preocupado", "preocupada"),
    ("aliviado", "aliviada"),
    ("incomodado", "incomodada"),
    ("nervoso", "nervosa"),
)


def _detect_story_gender(raw_text: str, pt_text: str = "") -> str:
    """Detecta o gênero do(a) narrador(a) a partir do texto original em inglês e/ou PT-BR."""
    raw_low = (raw_text or "").lower()
    pt_low = (pt_text or "").lower()
    f_score = 0
    m_score = 0

    en_fem = (
        r"\b(?:every girl|every woman|being a woman|being a girl|as a woman|as a girl|as a female"
        r"|i'?m a (?:woman|girl|female)|my husband|my boyfriend|my fianc[eé])\b"
    )
    en_masc = (
        r"\b(?:as a man|as a guy|being a man|i'?m a (?:man|guy|male)|my wife|my girlfriend|my fianc[eé]e)\b"
    )
    f_score += 4 * len(re.findall(en_fem, raw_low))
    m_score += 4 * len(re.findall(en_masc, raw_low))
    f_score += 4 * len(re.findall(r"(?:\(\s*[fF]\s*\d{1,2}\s*\)|\(\s*\d{1,2}\s*[fF]\s*\)|\bI\s*\(\s*\d{1,2}\s*[fF]\s*\)|\b\d{1,2}[fF]\b)", raw_text or ""))
    m_score += 4 * len(re.findall(r"(?:\(\s*[mM]\s*\d{1,2}\s*\)|\(\s*\d{1,2}\s*[mM]\s*\)|\bI\s*\(\s*\d{1,2}\s*[mM]\s*\)|\b\d{1,2}[mM]\b)", raw_text or ""))

    pt_fem = (
        r"\b(?:sou|sendo|ser|como)\s+(?:uma?\s+)?(?:mulher|garota|menina|moça)\b"
        r"|\btoda\s+(?:garota|mulher|menina)\b"
        r"|\bmeu\s+(?:marido|noivo|namorado)\b"
        r"|\bnova\s+esposa\b"
    )
    pt_masc = (
        r"\b(?:sou|sendo|ser|como)\s+(?:um\s+)?(?:homem|cara|rapaz|garoto)\b"
        r"|\bminha\s+(?:esposa|noiva|namorada)\b"
    )
    f_score += 4 * len(re.findall(pt_fem, pt_low))
    m_score += 4 * len(re.findall(pt_masc, pt_low))

    if f_score > m_score:
        return "female"
    if m_score > f_score:
        return "male"
    return ""


def _fix_female_first_person_pt(text: str) -> str:
    """Corrige adjetivos/particípios masculinos em 1ª pessoa gerados por tradução automática quando a narradora é mulher."""
    out = text
    verbs = r"(?:me\s+sinto|sinto-me|estou|estava|fiquei|fico|sou)"
    intensifiers = r"(?:\s+(?:muito|completamente|tão|totalmente|meio|bem))?"
    for masc, fem in _FEMALE_1P_ADJECTIVES:
        out = re.sub(
            rf"\b({verbs}{intensifiers}\s+){masc}\b",
            rf"\1{fem}",
            out,
            flags=re.IGNORECASE,
        )
    return out


_META_REDDIT_RE = re.compile(
    r"(fiquem seguros|stay safe|alguém mais já passou|alguém já experimentou algo semelhante"
    r"|did anything similar|experienced anything similar|alguém já lidou com algo semelhante|como você lidou com isso|escrevendo isso agora|obrigado por ler"
    r"|thanks for reading|apreciaria especialmente ouvir médiuns|hearing from mediums"
    r"|como você interpretaria isso|what would you recommend doing afterward"
    r"|desculpem os erros|sorry for formatting|english is not my first"
    r"|(?:i'?m )?sorry (?:if )?(?:the |this )?post (?:is|will be)|lamento que a postagem seja"
    r"|desculp(?:e|em) (?:se )?o (?:post|texto) (?:for|seja) (?:um pouco )?longo"
    r"|first time post(?:ing|er)|long time lurker|on mobile so sorry|throwaway account"
    r"|^(?:postagem\s+cruzada|cross[\s-]?post|originalmente\s+postado|edit(?:\s+to\s+add)?|edite(?:\s+para\s+adicionar)?|update|atualiza[çc][ãa]o)\b)",
    re.IGNORECASE,
)


def _strip_reddit_meta_sentences(sentences: list[str]) -> list[str]:
    """Remove perguntas/despedidas meta típicas de fórum que quebram o clímax narrativo do vídeo."""
    cleaned = [s for s in sentences if not _META_REDDIT_RE.search(s)]
    return cleaned if len(cleaned) >= 3 else sentences


def _is_third_person_story(sentences: list[str]) -> bool:
    full = " ".join(sentences).lower()
    first_p = len(re.findall(r"\b(eu|meu|minha|meus|minhas|acordei|fiquei|ouvi|vi|desci|corri|estava)\b", full))
    third_p = len(re.findall(r"\b(ela|ele|a mulher|o homem|seus filhos|sua mãe|sua irmã|seu marido)\b", full))
    has_explicit_i = bool(
        re.search(
            r"\b(eu\s+\w+|meu\s+\w+|minha\s+\w+|minhas\s+\w+|meus\s+\w+|a\s+mim|para\s+mim|comigo"
            r"|perguntei|acordei|desci|corri|fiquei\s+assustad|tenho\s+feito|trabalho\s+até)\b",
            full,
        )
    )
    return third_p >= first_p + 2 and not has_explicit_i


def _condense_preserving_climax(sentences: list[str], max_words: int = 340) -> list[str]:
    """Se o relato for longo, enxuga frases secundárias mas NUNCA corta pontos de virada nem o clímax!"""
    sentences = _strip_reddit_meta_sentences(sentences)
    total_w = sum(len(s.split()) for s in sentences)
    if total_w <= max_words or len(sentences) <= 6:
        return sentences

    # Preserva abertura (primeiras 2 frases) + clímax/desfecho (últimas 3 frases) e pontua pontos de virada do meio
    head = sentences[:2]
    tail = sentences[-3:]
    middle = sentences[2:-3]

    used_words = sum(len(s.split()) for s in head + tail)
    budget_mid = max(40, max_words - used_words)

    kept_mid: list[str] = []
    if middle and budget_mid > 0:
        # Prioriza fortemente diálogos, aparições de personagens e ações físicas de virada!
        turning_re = re.compile(
            r'(["“”]|carro lá fora|janela|porão|fornalha|escada|algema|pulsos|corra|sussurr|sibilou|piano'
            r'|acordei meu marido|acendemos as luzes|banca de jornal|mensagem|médico|espelho|vulto|fantasma'
            r'|vestido|rosto|cabelo|olhos|sorriso|luz|acendeu|apagaram|porta se abriu|abriu a porta'
            r'|debaixo da cama|sob a cama|monstro|garra|berço|bebê|criança|jovem|menina|garota'
            r'|sombra|sangue|grit|retrovisor|posto)',
            re.IGNORECASE,
        )
        action_re = re.compile(
            r"(porta|ouvi|vi|olhei|disse|falou|grit|corri|medo|estranho|barulho|noite|entrou|saiu|ligou|pediu|recusou|filh|marido|mulher)",
            re.IGNORECASE,
        )
        scored = [
            (
                idx,
                (4 if turning_re.search(s) else 0)
                + (3 if idx > 0 and turning_re.search(middle[idx - 1]) else 0)
                + (2 if action_re.search(s) else 0)
                + (1 if len(s.split()) <= 30 else 0),
                s,
            )
            for idx, s in enumerate(middle)
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        picked_indices: list[int] = []
        acc = 0
        for idx, _, s in scored:
            w = len(s.split())
            if acc + w <= budget_mid:
                picked_indices.append(idx)
                acc += w
        picked_indices.sort()
        kept_mid = [middle[i] for i in picked_indices]

    return head + kept_mid + tail


_TRANSITION_START_RE = re.compile(
    r"^(?:De manhã|Na manhã seguinte|No dia seguinte|Naquela noite|Mais tarde"
    r"|Depois de (?:uns|alguns|cerca|talvez)|Ao chegar|Quando cheguei|Quando voltei"
    r"|Peguei minha bebida|Voltei para o (?:meu )?carro|Verifiquei o endereço|A porta se abriu"
    r"|Quando o ônibus|Assim que saí|Corri para sair|Eu estava prestes a chegar|Então peguei"
    r"|Basta pegá-lo|Acabei largando|É que quando voltei)",
    re.IGNORECASE,
)


def _partition_into_six_beats(sentences: list[str], target_scenes: int = 6) -> list[str]:
    """Agrupa as frases em até 6 cenas equilibradas, quebrando também em viradas de local/tempo."""
    if not sentences:
        return []
    if len(sentences) <= target_scenes:
        return sentences

    total_words = sum(len(s.split()) for s in sentences)
    ideal_per_scene = max(14, total_words / target_scenes)

    chunks: list[str] = []
    cur_list: list[str] = []
    cur_words = 0

    for i, sent in enumerate(sentences):
        w = len(sent.split())
        remaining_sents = len(sentences) - i
        remaining_slots = target_scenes - len(chunks)

        if cur_list and (
            (cur_words + w > ideal_per_scene * 1.28 and remaining_sents >= remaining_slots)
            or (cur_words >= ideal_per_scene * 0.65 and _TRANSITION_START_RE.search(sent) and remaining_sents >= remaining_slots)
            or remaining_sents == remaining_slots - 1
        ):
            chunks.append(" ".join(cur_list))
            cur_list = [sent]
            cur_words = w
            if len(chunks) == target_scenes - 1:
                # Último slot absorve o restante final
                rest = [sent] + sentences[i + 1 :]
                chunks.append(" ".join(rest))
                cur_list = []
                break
        else:
            cur_list.append(sent)
            cur_words += w

    if cur_list:
        if len(chunks) < target_scenes:
            chunks.append(" ".join(cur_list))
        else:
            chunks[-1] = f"{chunks[-1]} {' '.join(cur_list)}".strip()

    return chunks[:target_scenes]


def _adapt_without_api_key(story: RedditStory, channel_key: str = "relatos") -> AdaptedScript:
    """Modo local gratuito em 2 etapas: extrai fatos, reescreve em PT-BR falado rítmico e divide em micro-cenas (4–6s)."""
    profile = get_channel(channel_key)
    facts = extract_story_facts(story)
    needs_tx = (story.lang != "pt") or _is_mostly_english(story.title) or _is_mostly_english(story.selftext)

    raw_title_clean = _sanitize_narration_text(story.title)
    raw_body_prose = _sanitize_narration_text(_convert_bullet_list_to_narrative(story.selftext))
    if needs_tx:
        raw_title_clean = _preprocess_english_slang(raw_title_clean)
        raw_body_prose = _preprocess_english_slang(raw_body_prose)
    raw_title_clean = re.sub(r"\s*\(\s*\d{0,2}\s*[mfMF]\s*\d{0,2}\s*\)", "", raw_title_clean).strip()
    raw_body_prose = re.sub(r"\s*\(\s*\d{0,2}\s*[mfMF]\s*\d{0,2}\s*\)", "", raw_body_prose).strip()

    title_pt = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(_ensure_pt_br(raw_title_clean, force_translate=needs_tx))))
    body_pt = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(_ensure_pt_br(raw_body_prose, force_translate=needs_tx))))

    siglas = [
        (r"\bEOB\b", "eu sou o babaca"),
        (r"\bNEOB\b", "não sou o babaca"),
        (r"\bAITA\b", "Eu sou o babaca"),
        (r"\bTIFU\b", "Hoje eu fiz besteira"),
    ]
    for pattern, repl in siglas:
        title_pt = re.sub(pattern, repl, title_pt, flags=re.IGNORECASE)
        body_pt = re.sub(pattern, repl, body_pt, flags=re.IGNORECASE)

    if title_pt.isupper() and len(title_pt) > 12:
        title_pt = title_pt.capitalize()
    if len(title_pt.split()) > 16:
        first_clause = re.split(r"[,;—–-]\s+|\s+e\s+aparentemente\s+", title_pt, maxsplit=1)[0].strip()
        title_pt = first_clause if 5 <= len(first_clause.split()) <= 16 else (" ".join(title_pt.split()[:14]).rstrip(",;:") + "...")

    detected_gender = facts.protagonist_gender or _detect_story_gender(f"{story.title} {story.selftext}", f"{title_pt} {body_pt}")
    if detected_gender == "female":
        body_pt = _fix_female_first_person_pt(body_pt)

    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", body_pt) if s.strip()]
    sentences = _strip_reddit_meta_sentences(raw_sentences)
    sentences = _polish_spoken_rhythm_pt_br(sentences, is_terror=(channel_key == "terror"))
    trimmed_sentences = _condense_preserving_climax(sentences, max_words=280)
    if not trimmed_sentences:
        trimmed_sentences = [body_pt[:500]]

    # Remove introduções lentas genéricas na primeira frase para começar direto no conflito
    if trimmed_sentences:
        trimmed_sentences[0] = re.sub(
            r"^(?:Bom,\s+|Ol[áa],\s+|Para\s+contextualizar[,:]?\s+|Antes\s+de\s+tudo[,:]?\s+|"
            r"Primeiro\s+quero\s+dizer\s+que\s+)",
            "",
            trimmed_sentences[0],
            flags=re.I,
        ).strip()
    trimmed_sentences = [
        (s[0].upper() + s[1:]) if (s and s[0].islower()) else s
        for s in trimmed_sentences
        if s
    ]
    trimmed_sentences[-1] = re.sub(r"[,;:]+\s*$", "", trimmed_sentences[-1])
    if trimmed_sentences[-1] and trimmed_sentences[-1][-1] not in ".!?":
        trimmed_sentences[-1] = trimmed_sentences[-1] + "."

    is_3p = _is_third_person_story(trimmed_sentences)
    hook_q = ""
    if channel_key == "terror":
        if not trimmed_sentences[-1].endswith("?"):
            hook_q = (
                "E você... o que teria feito numa hora dessas?"
                if is_3p
                else "E você... o que teria feito se visse isso?"
            )
        protagonist = (
            "a frightened yellow LEGO minifigure wearing a dark grey plastic jacket, "
            "holding a glowing miniature LEGO flashlight"
        )
        moods = [
            "standing alone in a dimly lit LEGO room at night with eerie long shadows",
            "noticing an unsettling detail in silence under cold blue moonlight",
            "approaching a half-open door with rising suspense",
            "freezing in shock at a terrifying unexpected sight",
            "backing away in panic with pounding heart",
            "lingering haunting aftermath under flickering streetlamp light",
        ]
        cta_caption = f"{title_pt}\n\nO que você faria nessa situação? Comente! ({profile.handle})"
    else:
        if not trimmed_sentences[-1].endswith("?"):
            hook_q = "E aí, o que vocês fariam no meu lugar?"
        protagonist = (
            "a relatable yellow LEGO minifigure protagonist with expressive printed eyebrows, "
            "modern brown plastic hairpiece, and a casual blue LEGO hoodie"
        )
        moods = [
            "establishing the everyday situation inside a detailed LEGO room",
            "explaining the dilemma with expressive hand gestures",
            "rising tension and unexpected request from another character",
            "dramatic turning point reaction shot",
            "confrontation and decisive action",
            "looking at the audience asking for judgment",
        ]
        cta_caption = f"{title_pt}\n\nQuem está certo nessa história? Comente! ({profile.handle})"

    total_words = sum(len(s.split()) for s in trimmed_sentences)
    # Cortes curtos de 4 a 6 segundos (~12 a 15 palavras por cena)
    target_n = min(len(trimmed_sentences), max(8, min(14, int(round(total_words / 14.0))))) if trimmed_sentences else 8
    target_n = max(min(len(trimmed_sentences), 4), target_n) if len(trimmed_sentences) >= 4 else len(trimmed_sentences)
    chunks = _partition_into_six_beats(trimmed_sentences, target_scenes=target_n)
    if hook_q and chunks:
        chunks[-1] = f"{chunks[-1]} {hook_q}".strip()

    from src.story_director import _EXPLICIT_VISUAL_THREAT_RE, select_scene_template

    scenes: list[SceneSpec] = []
    for idx, narration in enumerate(chunks, start=1):
        mood = moods[(idx - 1) % len(moods)]
        prompt = f"{protagonist}, {mood}, {profile.lego_style_suffix}"
        has_vis_threat = bool(_EXPLICIT_VISUAL_THREAT_RE.search(narration))
        tpl_name = select_scene_template(
            narration=narration,
            horror_theme=facts.horror_theme,
            has_visual_threat=has_vis_threat,
        )
        scenes.append(
            SceneSpec(
                index=idx,
                narration=narration,
                lego_prompt=prompt,
                shot_config={"scene_template": tpl_name},
            )
        )

    prot_prof = _build_protagonist_profile(detected_gender, f"{title_pt} {body_pt}".lower(), facts.main_location)
    short_title = title_pt[:62] + ("..." if len(title_pt) > 62 else "")
    return AdaptedScript(
        story_id=story.post_id,
        subreddit=story.subreddit,
        author=story.author,
        upvotes_display=_format_count(story.score),
        comments_display=_format_count(story.num_comments),
        hook_title_pt=title_pt,
        protagonist_lego=protagonist,
        scenes=scenes,
        youtube_title=short_title,
        caption_text=cta_caption,
        hashtags=profile.default_hashtags,
        protagonist_gender=detected_gender,
        protagonist_profile=prot_prof,
    )


def ensure_script_pt_br(script: AdaptedScript) -> AdaptedScript:
    """Valida e garante que título, todas as cenas, título do YouTube e legenda estejam 100% em PT-BR."""
    if not script.protagonist_gender:
        script.protagonist_gender = _detect_story_gender("", script.full_narration())

    if _is_mostly_english(script.hook_title_pt):
        script.hook_title_pt = _ensure_pt_br(script.hook_title_pt, force_translate=True)
        if script.hook_title_pt.isupper() and len(script.hook_title_pt) > 12:
            script.hook_title_pt = script.hook_title_pt.capitalize()
    script.hook_title_pt = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(script.hook_title_pt)))

    for scene in script.scenes:
        scene.narration = _convert_bullet_list_to_narrative(scene.narration)
        if _is_mostly_english(scene.narration):
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", scene.narration) if s.strip()]
            fixed = [
                _ensure_pt_br(s, force_translate=True) if _is_mostly_english(s) else s
                for s in sents
            ]
            scene.narration = " ".join(fixed).strip()
        scene.narration = _sync_time_of_day_to_night(_sanitize_narration_text(_polish_pt_br_idioms(scene.narration)))
        if script.protagonist_gender == "female":
            scene.narration = _fix_female_first_person_pt(scene.narration)

    if _is_mostly_english(script.youtube_title):
        tr_yt = _ensure_pt_br(script.youtube_title, force_translate=True)
        script.youtube_title = tr_yt[:62] + ("..." if len(tr_yt) > 62 else "")

    cap_lines = script.caption_text.splitlines()
    if cap_lines and _is_mostly_english(cap_lines[0]):
        cap_lines[0] = script.hook_title_pt
        script.caption_text = "\n".join(cap_lines)

    return script


def detect_horror_theme(
    raw_text: str,
    pt_text: str = "",
    subreddit: str = "",
    explicit_theme: str = "",
) -> str:
    """Detecta o pilar temático ('skinwalker' vs 'assombracao') a partir do relato e subreddit."""
    if explicit_theme in ("skinwalker", "assombracao"):
        return explicit_theme

    combined = f"{raw_text}\n{pt_text}".lower()
    skin_hits = len(
        re.findall(
            r"\b(?:skin\s*walker|mimic\w*|fleshgait|crawler|wendigo|whistl\w*|assobi\w*|"
            r"imitating\s+my\s+voice|imitando\s+(?:a\s+)?(?:minha\s+)?voz|in\s+the\s+woods|"
            r"backwoods|forest|camping|trail|floresta|mata|acampamento|estrada\s+deserta)\b",
            combined,
        )
    )
    haunt_hits = len(
        re.findall(
            r"\b(?:ghost|haunted|shadow\s+figure|poltergeist|footsteps|upstairs|night\s+shift|"
            r"hallway|corridor|stairwell|attic|basement|mirror|fantasma|assombra[çc][ãa]o|"
            r"vulto|sombra|corredor|escada|quarto|casa|espelho|turno\s+da\s+madrugada)\b",
            combined,
        )
    )
    if skin_hits > haunt_hits:
        return "skinwalker"
    if haunt_hits > skin_hits:
        return "assombracao"
    if subreddit.lower() in {"skinwalkers", "crawlersightings", "humanoidencounters", "backwoodscreepy", "thetruthishere"}:
        return "skinwalker"
    return "assombracao"


def assign_3d_scene_metadata(
    script: AdaptedScript,
    channel_key: str = "terror",
    theme_override: str = "",
) -> AdaptedScript:
    """Preenche `shot_config` via Diretor Visual + coesão + síntese de ativos faltantes antes do render."""
    from src.dynamic_rig_builder import synthesize_missing_assets
    from src.story_director import plan_3d_directives_for_script, validate_scene_cohesion

    resolved_theme = theme_override or script.horror_theme or detect_horror_theme(
        "", script.full_narration(), subreddit=script.subreddit
    )
    if channel_key == "terror" and not script.horror_theme:
        script.horror_theme = resolved_theme

    if not script.protagonist_profile:
        script.protagonist_profile = _build_protagonist_profile(
            script.protagonist_gender or "male",
            script.full_narration().lower(),
            "",
        )

    metas = plan_3d_directives_for_script(script, channel_key=channel_key, force_gemini=True)
    for sc, meta in zip(script.scenes, metas):
        existing_cfg = dict(sc.shot_config) if isinstance(sc.shot_config, dict) else {}
        existing_cfg.update(meta)
        sc.shot_config = existing_cfg

    synthesize_missing_assets(script, directives=metas)
    metas = validate_scene_cohesion(
        metas,
        narrations=[sc.narration for sc in script.scenes],
        auto_fix=True,
    )
    for sc, meta in zip(script.scenes, metas):
        existing_cfg = dict(sc.shot_config) if isinstance(sc.shot_config, dict) else {}
        existing_cfg.update(meta)
        sc.shot_config = existing_cfg

    return script


def split_long_scenes_for_pacing(
    script: AdaptedScript,
    max_words_per_scene: int = 16,
) -> AdaptedScript:
    """Frente 4: quebra trechos descritivos longos (>18 palavras / >6s) em sub-cenas curtas de 4–6 segundos."""
    if not script.scenes:
        return script
    new_scenes: list[SceneSpec] = []
    for sc in script.scenes:
        text = (sc.narration or "").strip()
        words = text.split()
        if len(words) <= max_words_per_scene + 2:
            new_scenes.append(
                SceneSpec(
                    index=len(new_scenes) + 1,
                    narration=text,
                    lego_prompt=sc.lego_prompt,
                    shot_config=dict(sc.shot_config) if isinstance(sc.shot_config, dict) else None,
                )
            )
            continue

        # Divide em sentenças ou cláusulas naturais
        raw_parts = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", text) if p.strip()]
        units: list[str] = []
        for rp in raw_parts:
            if len(rp.split()) > max_words_per_scene + 2:
                sub = [c.strip() for c in re.split(r"(?<=[,;:])\s+", rp) if c.strip()]
                units.extend(sub)
            else:
                units.append(rp)

        buckets: list[str] = []
        cur: list[str] = []
        cur_w = 0
        for u in units:
            uw = len(u.split())
            if cur and cur_w + uw > max_words_per_scene and cur_w >= 6:
                buckets.append(" ".join(cur))
                cur = [u]
                cur_w = uw
            else:
                cur.append(u)
                cur_w += uw
        if cur:
            if buckets and cur_w < 5:
                buckets[-1] = f"{buckets[-1]} {' '.join(cur)}".strip()
            else:
                buckets.append(" ".join(cur))

        # Se ainda restou um bloco gigante sem pontuação, divide equilibrado por palavras
        final_chunks: list[str] = []
        for b in buckets:
            bw = b.split()
            if len(bw) > max_words_per_scene + 4:
                mid = len(bw) // 2
                final_chunks.append(" ".join(bw[:mid]).rstrip(",;:") + "...")
                final_chunks.append(" ".join(bw[mid:]))
            else:
                final_chunks.append(b)

        for chunk_txt in final_chunks:
            chunk_clean = chunk_txt.strip()
            if chunk_clean and chunk_clean[0].islower():
                chunk_clean = chunk_clean[0].upper() + chunk_clean[1:]
            new_scenes.append(
                SceneSpec(
                    index=len(new_scenes) + 1,
                    narration=chunk_clean,
                    lego_prompt=sc.lego_prompt,
                    shot_config=dict(sc.shot_config) if isinstance(sc.shot_config, dict) else None,
                )
            )
    script.scenes = new_scenes
    return script


def adapt_story(
    story: RedditStory,
    channel_key: str = "relatos",
    theme_override: str = "",
) -> AdaptedScript:
    """Adapta um post do Reddit para o canal escolhido ('relatos' ou 'terror'), sempre 100% em PT-BR."""
    import src.config as _cfg

    active_key = (_cfg.GEMINI_API_KEY or GEMINI_API_KEY).strip()
    if active_key:
        try:
            script = _adapt_with_gemini(story, channel_key=channel_key)
        except Exception as exc:
            print(f"[Aviso] Erro no Gemini após retries/fallback ({exc}). Usando adaptador local gratuito PT-BR...")
            script = _adapt_without_api_key(story, channel_key=channel_key)
    else:
        script = _adapt_without_api_key(story, channel_key=channel_key)

    script = ensure_script_pt_br(script)
    if channel_key == "terror":
        script = split_long_scenes_for_pacing(script, max_words_per_scene=16)
        script.horror_theme = detect_horror_theme(
            f"{story.title}\n{story.selftext}",
            script.full_narration(),
            subreddit=story.subreddit,
            explicit_theme=theme_override or getattr(story, "detected_theme", ""),
        )
    if channel_key in ("terror", "lendas", "apocalipse"):
        script = assign_3d_scene_metadata(script, channel_key=channel_key, theme_override=theme_override)

    out_file = STORIES_DIR / f"script_{channel_key}_{script.story_id}.json"
    out_file.write_text(json.dumps(script.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return script


def load_script_file(path: str | Path) -> AdaptedScript:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return AdaptedScript.from_dict(data)
