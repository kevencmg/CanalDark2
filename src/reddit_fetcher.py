"""Módulo para buscar, filtrar e pontuar histórias reais em alta no Reddit (PRAW / JSON público / Arctic Shift)."""

from __future__ import annotations

import json
import math
import random
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Iterable
from urllib.parse import quote_plus
import requests

from src.config import (
    DEFAULT_SUBREDDITS_BR,
    DEFAULT_SUBREDDITS_EN,
    DEFAULT_SUBREDDITS_HORROR,
    DEFAULT_SUBREDDITS_HORROR_BR,
    HORROR_SEARCH_QUERIES_ASSOMBRACAO,
    HORROR_SEARCH_QUERIES_SKINWALKER,
    MIN_STORY_CHARS_LONG,
    MIN_STORY_CHARS_SHORT,
    REDDIT_CLIENT_ID,
    REDDIT_CLIENT_SECRET,
    REDDIT_USER_AGENT,
    SEEN_POSTS_FILE,
    STORIES_DIR,
    SUBREDDITS_ASSOMBRACAO,
    SUBREDDITS_SKINWALKER,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

_SKINWALKER_SIGNALS: list[tuple[str, re.Pattern[str], float]] = [
    ("skinwalker", re.compile(r"\bskin\s*walker\b", re.I), 10.0),
    ("mimic", re.compile(r"\b(?:mimic|mimicking|mimicked|fleshgait|not[- ]a[- ]deer)\b", re.I), 9.5),
    ("imitating_voice", re.compile(r"\b(?:imitat\w+\s+(?:my|his|her|their|someone'?s)?\s*voice|sounded\s+just\s+like|called\s+my\s+name|imitando\s+(?:a\s+)?(?:minha\s+)?voz)\b", re.I), 9.0),
    ("whistling_night", re.compile(r"\b(?:whistl\w+|assobi\w+)\b", re.I), 6.5),
    ("crawler_pale", re.compile(r"\b(?:crawler|wendigo|tall\s+and\s+pale|pale\s+creature|long\s+limbs|on\s+all\s+fours|glowing\s+eyes)\b", re.I), 8.0),
    ("woods_forest", re.compile(r"\b(?:in\s+the\s+woods|deep\s+woods|backwoods|forest|camping|tent|cabin|trail|floresta|mata|acampamento)\b", re.I), 5.5),
    ("empty_road", re.compile(r"\b(?:empty\s+road|dirt\s+road|lonely\s+road|highway\s+at\s+night|estrada\s+deserta)\b", re.I), 5.0),
]

_ASSOMBRACAO_SIGNALS: list[tuple[str, re.Pattern[str], float]] = [
    ("shadow_figure", re.compile(r"\b(?:shadow\s+figure|shadow\s+person|dark\s+figure|silhouette|vulto|sombra)\b", re.I), 9.0),
    ("haunted_house", re.compile(r"\b(?:haunted\s+house|haunted|poltergeist|ghost|apparition|assombra[çc][ãa]o|fantasma)\b", re.I), 8.0),
    ("footsteps_upstairs", re.compile(r"\b(?:footsteps\s+upstairs|footsteps|walking\s+upstairs|passos\s+(?:no\s+)?(?:corredor|andar\s+de\s+cima))\b", re.I), 8.5),
    ("night_shift", re.compile(r"\b(?:night\s+shift|graveyard\s+shift|security\s+guard|turno\s+(?:da\s+)?(?:noite|madrugada))\b", re.I), 8.0),
    ("nobody_there", re.compile(r"\b(?:nobody\s+(?:was\s+)?there|no\s+one\s+(?:was\s+)?there|no\s+one\s+home|home\s+alone|sozinho\s+em\s+casa)\b", re.I), 6.0),
    ("doors_knocks", re.compile(r"\b(?:door\s+slammed|doors\s+slamming|opened\s+by\s+itself|three\s+knocks|knocking|porta\s+bateu|três\s+batidas)\b", re.I), 7.5),
    ("indoor_horror", re.compile(r"\b(?:hallway|corridor|stairwell|basement|cellar|attic|mirror|whispering|3\s*am|3am|cold\s+spot|entity|demon|spirit)\b", re.I), 4.5),
]

_TRIVIAL_BAD_RE = re.compile(
    r"\b(?:toilet|clogged|poop|diarrhea|fart|toothpaste|pasta de dente|lost my keys|missing sock|laundry sock|shitpost|meme)\b",
    re.I,
)
_DISCUSSION_TITLE_RE = re.compile(
    r"^(?:\[?\s*(?:question|discussion|meta|request|help|meme|poll|theory|update)\s*\]?\s*:|anyone\s+know|does\s+anyone|has\s+anyone|what\s+do\s+you\s+think|looking\s+for)\b",
    re.I,
)
_FIRST_PERSON_RE = re.compile(r"\b(?:i|i'm|i've|i'd|my|me|we|our|eu|meu|minha|nós|nosso)\b", re.I)

_VISUAL_SIGHTING_RE = re.compile(
    r"\b(?:saw|seen|staring|peeking|crawling|standing\s+(?:outside|there|by|in\s+the)|"
    r"figure|shadow\s*(?:figure|person)?|silhouette|glowing\s+eyes|eyes\s+(?:in\s+the|watching|staring)|"
    r"pale\s+(?:face|creature|woman|figure|man)|antlers|hooded|masked|ran\s+(?:toward|towards|after)|"
    r"walked\s+(?:toward|towards|into)|reflection|opened\s+by\s+itself|handle\s+(?:turned|shook|jiggled|rattled)|"
    r"knocked\s+on\s+the\s+(?:window|door)|headlights|approached|spotted|noticed\s+(?:someone|something|a\s+figure)|"
    r"vi\s+(?:um|uma|o|a|algo|algu[ée]m)|vulto|sombra|silhueta|olhos|reflexo|ma[çc]aneta)\b",
    re.I,
)
_VISUAL_STAGE_ENV_RE = re.compile(
    r"\b(?:window|door|hallway|corridor|bedroom|bed|couch|sofa|living\s+room|kitchen|bathroom|mirror|"
    r"porch|yard|backyard|attic|stairs|stairwell|basement|woods|forest|trees|pine|trail|cabin|"
    r"tent|campfire|camping|road|highway|car|pickup|truck|street\s*lamp|night\s+shift|"
    r"security\s+(?:camera|guard|room)|monitor|cctv|janela|porta|corredor|quarto|cama|sof[áa]|sala|"
    r"cozinha|banheiro|espelho|varanda|quintal|floresta|mata|trilha|estrada|carro|farol|barraca|fogueira|vigia)\b",
    re.I,
)
_AUDITORY_ONLY_REJECT_RE = re.compile(
    r"\b(?:never\s+saw\s+(?:anything|it|him|her|them)|didn'?t\s+see\s+(?:anything|anyone)|"
    r"couldn'?t\s+see\s+(?:anything|anyone)|saw\s+nothing|only\s+heard|just\s+heard\s+a?\s*(?:whistl|noise|sound|voice|scream)|"
    r"watching\s+an\s+arg|listen(?:ing)?\s+to\s+an\s+arg|"
    r"n[ãa]o\s+vi\s+nada|nunca\s+vi\s+nada|s[óo]\s+ouvi|apenas\s+ouvi)\b",
    re.I,
)


def has_visual_stageable_action(title: str, body: str) -> tuple[bool, str, int]:
    """Verifica se o relato contém eventos/locais visuais encenáveis (rejeita relatos apenas auditivos ou fórum)."""
    combined = f"{title or ''}\n{body or ''}"
    sighting_hits = {m.lower() for m in _VISUAL_SIGHTING_RE.findall(combined)}
    env_hits = {m.lower() for m in _VISUAL_STAGE_ENV_RE.findall(combined)}
    total_distinct = len(sighting_hits | env_hits)

    if _AUDITORY_ONLY_REJECT_RE.search(combined) and len(sighting_hits) < 2:
        return False, "auditory_only_or_meta", total_distinct
    if len(env_hits) == 0 or total_distinct < 2:
        return False, "no_visual_action", total_distinct
    if len(sighting_hits) == 0 and len(env_hits) < 3:
        return False, "insufficient_visual_events", total_distinct
    return True, "visual_action", total_distinct


_CAIRO_25D_UNSUPPORTED_RE = re.compile(
    r"\b(?:little\s+people|tiny\s+people|miniature\s+people|30\s*cm|\d+\s*inch(?:es)?\s+tall|"
    r"pessoinhas|homenzinhos|gnomes?|gnomos?|fair(?:y|ies)|fadas?|tentacles?|tent[áa]culos?|"
    r"spider\s+creature|centipede|centopeia|skinwalker\s+deer|antlered\s+(?:beast|creature)|"
    r"swarm|underwater|airplane|hospital\s+surgery|winged\s+monster)\b",
    re.I,
)

_CAIRO_25D_PILLARS: list[tuple[str, re.Pattern[str]]] = [
    (
        "humanoid_stalker",
        re.compile(
            r"\b(?:shadow\s+figure|shadow\s+person|tall\s+figure|pale\s+(?:woman|man|figure|face|creature)|"
            r"stalker|stranger|hooded|watching\s+me|staring\s+at\s+me|intruder|"
            r"vulto|sombra|estranho|encapuzad[oa]|intrus[oa]|invasor|silhueta)\b",
            re.I,
        ),
    ),
    (
        "home_haunting",
        re.compile(
            r"\b(?:bedroom|hallway|corridor|living\s+room|bathroom|mirror|window|door|closet|basement|"
            r"quarto|corredor|sala|banheiro|espelho|janela|porta|por[ãa]o)\b",
            re.I,
        ),
    ),
    (
        "night_road_vehicle",
        re.compile(
            r"\b(?:car|highway|rural\s+road|dirt\s+road|empty\s+road|bus|headlights|driver|pickup|truck|"
            r"carro|estrada|rodovia|[ôo]nibus|far[óo]is|farol|motorista)\b",
            re.I,
        ),
    ),
    (
        "woods_cabin",
        re.compile(
            r"\b(?:woods|forest|trail|cabin|camp(?:ing)?|backwoods|floresta|mata|trilha|cabana|acampamento)\b",
            re.I,
        ),
    ),
]


def is_cairo_25d_compatible(title: str, body: str) -> tuple[bool, str]:
    """Valida se a história se encaixa nos 4 pilares encenáveis pelo catálogo visual Cairo 2.5D."""
    combined = f"{title or ''}\n{body or ''}"
    if _CAIRO_25D_UNSUPPORTED_RE.search(combined):
        return False, "out_of_cairo_25d_catalog"

    matched_pillars = [name for name, pat in _CAIRO_25D_PILLARS if pat.search(combined)]
    if not matched_pillars:
        return False, "no_cairo_25d_pillar"
    return True, f"cairo_25d:{matched_pillars[0]}"


@dataclass
class RedditStory:
    post_id: str
    subreddit: str
    author: str
    title: str
    selftext: str
    score: int
    num_comments: int
    url: str
    created_utc: float
    lang: str  # "pt" ou "en"
    horror_score: float = 0.0
    detected_theme: str = ""  # "skinwalker" | "assombracao" | ""
    matched_signals: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def load_seen_posts() -> set[str]:
    if not SEEN_POSTS_FILE.exists():
        return set()
    try:
        data = json.loads(SEEN_POSTS_FILE.read_text(encoding="utf-8"))
        return set(data)
    except Exception:
        return set()


def mark_post_seen(post_id: str) -> None:
    seen = load_seen_posts()
    seen.add(post_id)
    SEEN_POSTS_FILE.write_text(
        json.dumps(sorted(seen), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def clean_reddit_text(text: str) -> str:
    """Remove links markdown, edits longos e formatações sujas do Reddit."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"(?im)^(edit(?:\s+to\s+add)?|edite(?:\s+para\s+adicionar)?|eta|atualiza[çc][ãa]o|update|tl\s*;?\s*dr)\s*:?.*$", "", text)
    text = re.sub(r"(?i)\b(?:edit\s+to\s+add|edite\s+para\s+adicionar|edit|edite|update|atualiza[çc][ãa]o)\s*:\s*", " ", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r"[*_~`#>]+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def compute_horror_relevance_score(
    title: str,
    body: str,
    raw_body: str = "",
    subreddit: str = "",
    upvotes: int = 0,
    target_theme: str = "auto",
    min_chars: int = MIN_STORY_CHARS_SHORT,
) -> tuple[float, str, list[str]]:
    """Calcula Horror Relevance Score e descarta perguntas, memes, links e relatos curtos."""
    if len(body) < min_chars:
        return -1.0, "", []

    # Descarta posts que eram basicamente links externos/promo
    if raw_body and ("http://" in raw_body or "https://" in raw_body):
        if len(body) < max(min_chars, int(len(raw_body) * 0.45)):
            return -1.0, "", []

    t_clean = title.strip()
    if (t_clean.endswith("?") and len(body) < 1200) or _DISCUSSION_TITLE_RE.search(t_clean):
        return -1.0, "", []

    combined = f"{t_clean}\n{body}"
    if _TRIVIAL_BAD_RE.search(combined):
        return -1.0, "", []

    # Filtro Visual-First: rejeita relatos puramente auditivos ("só ouvi um assobio, não vi nada") ou discussões de ARG/fórum
    is_visual, visual_reason, visual_count = has_visual_stageable_action(t_clean, body)
    if not is_visual:
        return -1.0, "", [visual_reason]

    is_cairo_ok, cairo_reason = is_cairo_25d_compatible(t_clean, body)
    if not is_cairo_ok:
        return -1.0, "", [cairo_reason]

    # Sinais temáticos (Skinwalker/Mimic/Mata vs Assombração/Paranormal)
    skinwalker_pts = 0.0
    haunt_pts = 0.0
    matched: list[str] = []

    for label, pat, weight in _SKINWALKER_SIGNALS:
        hits = len(pat.findall(combined))
        if hits > 0:
            skinwalker_pts += weight + min(2, hits - 1) * (weight * 0.25)
            matched.append(label)

    for label, pat, weight in _ASSOMBRACAO_SIGNALS:
        hits = len(pat.findall(combined))
        if hits > 0:
            haunt_pts += weight + min(2, hits - 1) * (weight * 0.25)
            matched.append(label)

    if (skinwalker_pts + haunt_pts) <= 0.0:
        return -1.0, "", []

    skin_subs = {s.lower() for s in SUBREDDITS_SKINWALKER}
    if skinwalker_pts > haunt_pts:
        detected_theme = "skinwalker"
    elif haunt_pts > skinwalker_pts:
        detected_theme = "assombracao"
    else:
        detected_theme = "skinwalker" if subreddit.lower() in skin_subs else "assombracao"

    # Bônus de narrativa em 1ª pessoa ("I", "my", "we")
    fp_count = len(_FIRST_PERSON_RE.findall(body))
    if fp_count >= 14:
        fp_bonus = 24.0
    elif fp_count >= 6:
        fp_bonus = 18.0
    elif fp_count >= 2:
        fp_bonus = 6.0
    else:
        fp_bonus = -12.0

    # Alinhamento ao tema solicitado
    theme_bonus = 0.0
    if target_theme in ("skinwalker", "assombracao"):
        theme_bonus = 22.0 if detected_theme == target_theme else -15.0

    engagement_bonus = min(18.0, math.log1p(max(0, upvotes)) * 2.5)
    structure_bonus = 5.0 if body.count("\n") >= 2 else 0.0
    visual_bonus = min(12.0, visual_count * 1.8)
    cairo_bonus = 10.0
    matched.append("visual_action")
    matched.append("cairo_25d_compatible")

    total = skinwalker_pts + haunt_pts + fp_bonus + theme_bonus + engagement_bonus + structure_bonus + visual_bonus + cairo_bonus
    return round(total, 2), detected_theme, matched[:8]


def _fetch_via_praw(
    subreddit: str,
    query: str | None,
    sort: str,
    time_filter: str,
    limit: int,
) -> list[dict]:
    """Busca opcional via PRAW caso REDDIT_CLIENT_ID e REDDIT_CLIENT_SECRET estejam configurados."""
    if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
        return []
    try:
        import praw  # type: ignore
    except ImportError:
        return []

    reddit = praw.Reddit(
        client_id=REDDIT_CLIENT_ID,
        client_secret=REDDIT_CLIENT_SECRET,
        user_agent=REDDIT_USER_AGENT,
    )
    sub = reddit.subreddit(subreddit)
    if query:
        items = sub.search(query, sort=sort, time_filter=time_filter, limit=limit)
    elif sort == "hot":
        items = sub.hot(limit=limit)
    else:
        items = sub.top(time_filter=time_filter, limit=limit)

    raw_posts: list[dict] = []
    for s in items:
        raw_posts.append(
            {
                "id": s.id,
                "subreddit": getattr(s.subreddit, "display_name", subreddit),
                "author": str(s.author) if s.author else "anonimo",
                "title": s.title or "",
                "selftext": getattr(s, "selftext", "") or "",
                "score": int(getattr(s, "score", 0)),
                "num_comments": int(getattr(s, "num_comments", 0)),
                "permalink": getattr(s, "permalink", f"/r/{subreddit}/comments/{s.id}/"),
                "created_utc": float(getattr(s, "created_utc", 0.0)),
                "stickied": bool(getattr(s, "stickied", False)),
                "pinned": bool(getattr(s, "pinned", False)),
                "over_18": bool(getattr(s, "over_18", False)),
                "is_self": bool(getattr(s, "is_self", True)),
            }
        )
    return raw_posts


def _fetch_via_arctic_shift(subreddit: str, limit: int) -> tuple[list[dict], str | None]:
    """Busca posts via Arctic Shift Reddit Mirror com retry brando para evitar 422 por rate-limit."""
    last_err: str | None = None
    for req_lim, wait_s in ((min(100, max(limit * 3, 60)), 0.0), (40, 1.2)):
        if wait_s > 0:
            time.sleep(wait_s)
        url = (
            f"https://arctic-shift.photon-reddit.com/api/posts/search"
            f"?subreddit={subreddit}&limit={req_lim}&before=5d&sort=desc"
        )
        try:
            resp = requests.get(url, headers=HEADERS, timeout=14)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                if data:
                    return data, None
            else:
                last_err = f"ArcticShift HTTP {resp.status_code}"
                if resp.status_code != 422:
                    break
        except Exception as exc:
            last_err = str(exc)
    return [], last_err


def _fetch_via_reddit_json(
    subreddit: str,
    query: str | None,
    sort: str,
    time_filter: str,
    limit: int,
) -> tuple[list[dict], str | None]:
    """Fallback para endpoints JSON públicos do Reddit (search.json e listing .json)."""
    last_err: str | None = None
    if query:
        q_enc = quote_plus(query)
        urls = (
            f"https://www.reddit.com/r/{subreddit}/search.json?q={q_enc}&restrict_sr=1&sort={sort}&t={time_filter}&limit={limit}&raw_json=1",
            f"https://old.reddit.com/r/{subreddit}/search.json?q={q_enc}&restrict_sr=1&sort={sort}&t={time_filter}&limit={limit}&raw_json=1",
        )
    else:
        urls = (
            f"https://www.reddit.com/r/{subreddit}/{sort}.json?t={time_filter}&limit={limit}&raw_json=1",
            f"https://old.reddit.com/r/{subreddit}/{sort}.json?t={time_filter}&limit={limit}&raw_json=1",
        )

    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=12)
            if resp.status_code == 200:
                children = resp.json().get("data", {}).get("children", [])
                return [c.get("data", {}) for c in children], None
            last_err = f"Reddit HTTP {resp.status_code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.35)
    return [], last_err


def _raw_to_stories(
    raw_posts: list[dict],
    subreddit: str,
    seen: set[str],
    min_words: int,
    max_words: int,
    min_chars: int,
    horror_mode: bool,
    target_theme: str,
    query: str | None = None,
) -> list[RedditStory]:
    br_subs = {s.lower() for s in (DEFAULT_SUBREDDITS_BR + DEFAULT_SUBREDDITS_HORROR_BR)}
    lang = "pt" if subreddit.lower() in br_subs else "en"
    stories: list[RedditStory] = []
    q_terms = [t.lower() for t in re.findall(r"[a-zA-ZÀ-ÿ0-9]+", query or "") if len(t) >= 3]

    for post in raw_posts:
        post_id = str(post.get("id", ""))
        if not post_id or post_id in seen:
            continue
        if post.get("stickied") or post.get("pinned") or post.get("over_18"):
            continue
        if not post.get("is_self", True):
            continue

        raw_body = (post.get("selftext") or "").strip()
        if not raw_body or raw_body in {"[removed]", "[deleted]"}:
            continue

        body = clean_reddit_text(raw_body)
        if len(body) < min_chars:
            continue
        words = body.split()
        if not (min_words <= len(words) <= max_words):
            continue

        title_clean = clean_reddit_text(post.get("title", ""))
        upvotes = int(post.get("score", 0))

        h_score = 0.0
        d_theme = ""
        signals: list[str] = []

        if horror_mode:
            h_score, d_theme, signals = compute_horror_relevance_score(
                title=title_clean,
                body=body,
                raw_body=raw_body,
                subreddit=subreddit,
                upvotes=upvotes,
                target_theme=target_theme,
                min_chars=min_chars,
            )
            if h_score < 0:
                continue
        else:
            if raw_body and ("http://" in raw_body or "https://" in raw_body) and len(body) < min_chars:
                continue

        if q_terms:
            haystack = f"{title_clean} {body}".lower()
            q_hits = sum(1 for qt in q_terms if qt in haystack)
            if query and query.lower() in haystack:
                h_score += 8.0
            elif q_hits > 0:
                h_score += q_hits * 2.5

        permalink = post.get("permalink") or f"/r/{subreddit}/comments/{post_id}/"
        stories.append(
            RedditStory(
                post_id=post_id,
                subreddit=post.get("subreddit", subreddit),
                author=post.get("author", "anonimo"),
                title=title_clean,
                selftext=body,
                score=upvotes,
                num_comments=int(post.get("num_comments", 0)),
                url=f"https://www.reddit.com{permalink}",
                created_utc=float(post.get("created_utc", 0.0)),
                lang=lang,
                horror_score=round(h_score, 2),
                detected_theme=d_theme,
                matched_signals=signals,
            )
        )

    if horror_mode:
        stories.sort(key=lambda s: (s.horror_score, s.score), reverse=True)
    else:
        stories.sort(key=lambda s: s.score, reverse=True)
    return stories


def fetch_subreddit_posts(
    subreddit: str,
    sort: str = "top",
    time_filter: str = "week",
    limit: int = 25,
    min_words: int = 75,
    max_words: int = 420,
    allow_seen: bool = False,
    query: str | None = None,
    min_chars: int | None = None,
    target_theme: str = "auto",
    is_horror: bool | None = None,
    _raw_cache: dict[str, list[dict]] | None = None,
) -> list[RedditStory]:
    """Busca histórias filtradas e pontuadas por relevância (suporta PRAW, Reddit Search JSON e Arctic Shift)."""
    seen = set() if allow_seen else load_seen_posts()
    horror_mode = (
        is_horror
        if is_horror is not None
        else (subreddit.lower() in {s.lower() for s in DEFAULT_SUBREDDITS_HORROR})
    )
    eff_min_chars = min_chars if min_chars is not None else (MIN_STORY_CHARS_SHORT if horror_mode else 0)

    raw_posts: list[dict] = []
    last_err: str | None = None

    # 1) PRAW autenticado (quando credenciais estão disponíveis)
    if REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET:
        try:
            raw_posts = _fetch_via_praw(subreddit, query, sort, time_filter, limit)
        except Exception as exc:
            last_err = str(exc)

    # 2) Cache local de lote (evita rate-limit 422 em buscas multi-query no Arctic Shift)
    cache_key = subreddit.lower()
    if not raw_posts and _raw_cache is not None and cache_key in _raw_cache:
        raw_posts = _raw_cache[cache_key]

    # 3) Arctic Shift Mirror (sem bloqueio 403)
    if not raw_posts:
        raw_posts, err_as = _fetch_via_arctic_shift(subreddit, limit=limit)
        if raw_posts and _raw_cache is not None:
            _raw_cache[cache_key] = raw_posts
        if err_as:
            last_err = err_as

    # 4) Fallback direto para Reddit Search/Listing JSON (alternando top/hot)
    if not raw_posts:
        raw_posts, err_rj = _fetch_via_reddit_json(subreddit, query, sort, time_filter, limit)
        if err_rj:
            last_err = err_rj

    if not raw_posts:
        raise RuntimeError(f"Não foi possível acessar r/{subreddit}: {last_err}")

    return _raw_to_stories(
        raw_posts=raw_posts,
        subreddit=subreddit,
        seen=seen,
        min_words=min_words,
        max_words=max_words,
        min_chars=eff_min_chars,
        horror_mode=horror_mode,
        target_theme=target_theme,
        query=query,
    )


def search_horror_stories(
    theme: str = "auto",
    count: int = 3,
    min_chars: int = MIN_STORY_CHARS_SHORT,
    min_words: int = 90,
    max_words: int = 1800,
    allow_seen: bool = False,
) -> list[RedditStory]:
    """Busca direcionada por Skinwalkers/Mimics e Assombrações com Horror Relevance Score."""
    if theme == "skinwalker":
        sub_pool = list(SUBREDDITS_SKINWALKER)
        queries = list(HORROR_SEARCH_QUERIES_SKINWALKER)
    elif theme == "assombracao":
        sub_pool = list(SUBREDDITS_ASSOMBRACAO)
        queries = list(HORROR_SEARCH_QUERIES_ASSOMBRACAO)
    else:
        # Intercala os 2 pilares para equilibrar criaturas na mata e assombrações
        sub_pool = []
        for a, b in zip(SUBREDDITS_SKINWALKER, SUBREDDITS_ASSOMBRACAO):
            sub_pool.extend([a, b])
        sub_pool.extend(SUBREDDITS_SKINWALKER[len(SUBREDDITS_ASSOMBRACAO) :])
        sub_pool.extend(SUBREDDITS_ASSOMBRACAO[len(SUBREDDITS_SKINWALKER) :])
        queries = []
        for a, b in zip(HORROR_SEARCH_QUERIES_SKINWALKER, HORROR_SEARCH_QUERIES_ASSOMBRACAO):
            queries.extend([a, b])
        queries.extend(HORROR_SEARCH_QUERIES_SKINWALKER[len(HORROR_SEARCH_QUERIES_ASSOMBRACAO) :])

    search_modes = [("top", "year"), ("top", "all"), ("hot", "week")]
    raw_cache: dict[str, list[dict]] = {}
    by_id: dict[str, RedditStory] = {}

    for idx, sub in enumerate(sub_pool):
        sort_m, t_filt = search_modes[idx % len(search_modes)]
        q_str = queries[idx % len(queries)] if queries else None
        try:
            found = fetch_subreddit_posts(
                subreddit=sub,
                sort=sort_m,
                time_filter=t_filt,
                limit=35,
                min_words=min_words,
                max_words=max_words,
                allow_seen=allow_seen,
                query=q_str,
                min_chars=min_chars,
                target_theme=theme,
                is_horror=True,
                _raw_cache=raw_cache,
            )
            for st in found:
                prev = by_id.get(st.post_id)
                if prev is None or st.horror_score > prev.horror_score:
                    by_id[st.post_id] = st
            time.sleep(0.45)
        except Exception as exc:
            print(f"[Aviso] Falha ao buscar r/{sub} ({q_str or sort_m}): {exc}")

        if len(by_id) >= max(10, count * 4) and idx >= 5:
            break

    candidates = sorted(by_id.values(), key=lambda s: (s.horror_score, s.score), reverse=True)
    if not candidates:
        return []

    if theme == "auto" and count >= 2:
        skin_cands = [c for c in candidates if c.detected_theme == "skinwalker"]
        haunt_cands = [c for c in candidates if c.detected_theme == "assombracao"]
        balanced: list[RedditStory] = []
        used_ids: set[str] = set()
        si, hi = 0, 0
        while len(balanced) < count and (si < len(skin_cands) or hi < len(haunt_cands)):
            if len(balanced) % 2 == 0 and si < len(skin_cands):
                pick = skin_cands[si]
                si += 1
            elif hi < len(haunt_cands):
                pick = haunt_cands[hi]
                hi += 1
            elif si < len(skin_cands):
                pick = skin_cands[si]
                si += 1
            else:
                break
            if pick.post_id not in used_ids:
                used_ids.add(pick.post_id)
                balanced.append(pick)
        return balanced[:count]

    return candidates[:count]


def pick_best_story(
    subreddits: Iterable[str] | None = None,
    prefer_lang: str = "any",
    category: str = "relatos",
    sort: str = "top",
    time_filter: str = "week",
    theme: str = "auto",
) -> RedditStory:
    """Procura nos subreddits configurados (Relatos ou Terror) e retorna uma história inédita."""
    if category == "terror" and subreddits is None and prefer_lang != "pt":
        resolved_theme = theme
        if resolved_theme == "auto":
            resolved_theme = "skinwalker" if (len(load_seen_posts()) % 2 == 0) else "assombracao"
        picked = search_horror_stories(
            theme=resolved_theme,
            count=1,
            min_chars=MIN_STORY_CHARS_SHORT,
            min_words=90,
            max_words=650,
        )
        if not picked and resolved_theme != "auto":
            picked = search_horror_stories(
                theme="auto",
                count=1,
                min_chars=MIN_STORY_CHARS_SHORT,
                min_words=90,
                max_words=650,
            )
        if picked:
            best = picked[0]
            raw_path = STORIES_DIR / f"raw_{best.post_id}.json"
            raw_path.write_text(json.dumps(best.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
            return best

    if subreddits is None:
        if category == "terror":
            pool = list(DEFAULT_SUBREDDITS_HORROR_BR if prefer_lang == "pt" else DEFAULT_SUBREDDITS_HORROR)
        elif prefer_lang == "pt":
            pool = list(DEFAULT_SUBREDDITS_BR)
        elif prefer_lang == "en":
            pool = list(DEFAULT_SUBREDDITS_EN)
        else:
            pool = list(DEFAULT_SUBREDDITS_BR) + list(DEFAULT_SUBREDDITS_EN)
    else:
        pool = list(subreddits)

    random.shuffle(pool)
    candidates: list[RedditStory] = []
    is_horror = category == "terror"
    for sub in pool:
        try:
            found = fetch_subreddit_posts(
                sub,
                sort=sort,
                time_filter=time_filter,
                min_words=90 if is_horror else 75,
                max_words=650 if is_horror else 420,
                min_chars=MIN_STORY_CHARS_SHORT if is_horror else 0,
                target_theme=theme,
                is_horror=is_horror,
            )
            if found:
                candidates.extend(found[:5])
                if len(candidates) >= 8:
                    break
        except Exception as exc:
            print(f"[Aviso] Falha ao buscar r/{sub}: {exc}")

    if not candidates:
        raise RuntimeError(
            "Nenhuma história inédita encontrada nos filtros atuais. "
            "Tente aumentar max_words ou usar time_filter='month'."
        )

    best = max(candidates[:6], key=lambda s: s.horror_score if is_horror else s.score)
    raw_path = STORIES_DIR / f"raw_{best.post_id}.json"
    raw_path.write_text(json.dumps(best.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return best


def pick_stories_for_long(
    count: int = 3,
    subreddits: Iterable[str] | None = None,
    prefer_lang: str = "any",
    category: str = "terror",
    sort: str = "top",
    time_filter: str = "month",
    min_words: int = 240,
    max_words: int = 2400,
    theme: str = "auto",
) -> list[RedditStory]:
    """Busca múltiplos relatos inéditos mais densos (>= 2.500 chars) para compor os 3 atos de um vídeo longo."""
    if category == "terror" and subreddits is None and prefer_lang != "pt":
        picked = search_horror_stories(
            theme=theme,
            count=count,
            min_chars=MIN_STORY_CHARS_LONG,
            min_words=max(240, min_words),
            max_words=max(max_words, 2800),
        )
        if len(picked) < count:
            extra = search_horror_stories(
                theme=theme,
                count=count,
                min_chars=1600,
                min_words=200,
                max_words=max(max_words, 2800),
            )
            seen_ids = {s.post_id for s in picked}
            for st in extra:
                if st.post_id not in seen_ids:
                    picked.append(st)
                    seen_ids.add(st.post_id)
                if len(picked) >= count:
                    break
        if picked:
            for st in picked[:count]:
                raw_path = STORIES_DIR / f"raw_{st.post_id}.json"
                raw_path.write_text(json.dumps(st.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
            return picked[:count]

    if subreddits is None:
        if category == "terror":
            pool = list(DEFAULT_SUBREDDITS_HORROR_BR if prefer_lang == "pt" else DEFAULT_SUBREDDITS_HORROR)
        elif prefer_lang == "pt":
            pool = list(DEFAULT_SUBREDDITS_BR)
        elif prefer_lang == "en":
            pool = list(DEFAULT_SUBREDDITS_EN)
        else:
            pool = list(DEFAULT_SUBREDDITS_BR) + list(DEFAULT_SUBREDDITS_EN)
    else:
        pool = list(subreddits)

    collected: list[RedditStory] = []
    seen_ids: set[str] = set()
    is_horror = category == "terror"

    for floor_chars in (MIN_STORY_CHARS_LONG if is_horror else 1200, 1400):
        for sub in pool:
            if len(collected) >= count * 3:
                break
            try:
                found = fetch_subreddit_posts(
                    sub,
                    sort=sort,
                    time_filter=time_filter,
                    limit=35,
                    min_words=min_words if floor_chars >= 2000 else 160,
                    max_words=max_words,
                    min_chars=floor_chars,
                    target_theme=theme,
                    is_horror=is_horror,
                )
                for st in found:
                    if st.post_id not in seen_ids:
                        seen_ids.add(st.post_id)
                        collected.append(st)
            except Exception as exc:
                print(f"[Aviso] Falha ao buscar r/{sub} para modo longo: {exc}")
        if len(collected) >= count:
            break

    if not collected:
        raise RuntimeError(
            "Nenhum relato longo inédito encontrado no Reddit com os filtros atuais."
        )

    if is_horror:
        collected.sort(key=lambda s: (len(s.selftext) >= MIN_STORY_CHARS_LONG, s.horror_score, s.score), reverse=True)
    else:
        collected.sort(key=lambda s: (len(s.selftext.split()) >= 260, s.score), reverse=True)

    picked = collected[:count]
    for st in picked:
        raw_path = STORIES_DIR / f"raw_{st.post_id}.json"
        raw_path.write_text(json.dumps(st.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return picked
