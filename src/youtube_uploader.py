"""Upload automatizado para YouTube Shorts via YouTube Data API v3 (OAuth 2.0 Multi-Canal).

Destaques:
- Isolamento de sessão por canal: salva tokens separados em `credentials/youtube_token_<canal>.json`
  (`relatos`, `terror`, `lendas`, `apocalipse`), permitindo vincular cada canal a uma Conta de Marca diferente!
- Detecta automaticamente qualquer arquivo `client_secret*.json` colocado na pasta `credentials/`.
- Lê título, descrição e tags diretamente do `script.json` da pasta do vídeo e salva o comprovante
  de publicação (`youtube_upload.json`) com o link direto do Short!
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from src.config import BASE_DIR
from src.channels import get_channel

CREDENTIALS_DIR = BASE_DIR / "credentials"
CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def find_client_secret_file(channel_key: str) -> Path:
    """Procura o JSON de credencial OAuth Desktop baixado do Google Cloud Console em `credentials/`."""
    specific = CREDENTIALS_DIR / f"client_secret_{channel_key}.json"
    if specific.exists():
        return specific

    default_file = CREDENTIALS_DIR / "client_secret.json"
    if default_file.exists():
        return default_file

    matches = sorted(
        p for p in CREDENTIALS_DIR.glob("client_secret*.json")
        if not p.name.startswith("youtube_token_")
    )
    if matches:
        return matches[0]

    raise FileNotFoundError(
        f"Arquivo OAuth `client_secret.json` não encontrado em:\n"
        f"  {CREDENTIALS_DIR}\n\n"
        "Como gerar (leva 2 minutos no Google Cloud Console):\n"
        "  1. Acesse https://console.cloud.google.com/apis/library/youtube.googleapis.com e clique em ATIVAR (YouTube Data API v3).\n"
        "  2. Em 'Tela de permissão OAuth' (OAuth consent screen), configure como Externo e adicione seu e-mail em 'Usuários de teste'.\n"
        "  3. Em 'Credenciais' -> '+ Criar Credenciais' -> 'ID do cliente OAuth' -> Tipo: 'App para computador' (Desktop app).\n"
        "  4. Baixe o JSON e salve dentro da pasta:\n"
        f"     {CREDENTIALS_DIR / 'client_secret.json'}"
    )


def get_authenticated_youtube_service(channel_key: str, force_reauth: bool = False) -> Any:
    """Autentica via OAuth 2.0 (abre o navegador apenas na 1ª vez de cada canal) e retorna o cliente YouTube."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    profile = get_channel(channel_key)
    token_path = CREDENTIALS_DIR / f"youtube_token_{channel_key}.json"
    creds: Credentials | None = None

    if token_path.exists() and not force_reauth:
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
        except Exception:
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token and not force_reauth:
            print(f"[YouTube API] Renovando token de acesso do canal '{profile.display_name}'...")
            creds.refresh(Request())
        else:
            secret_file = find_client_secret_file(channel_key)
            print(f"\n[YouTube API] Autenticação inicial para o canal: {profile.display_name} ({profile.handle})")
            print("  -> Uma janela do navegador será aberta. Selecione a conta/canal correto do YouTube e autorize!")
            flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), YOUTUBE_SCOPES)
            creds = flow.run_local_server(port=8765, prompt="select_account", timeout_seconds=600)

        token_path.write_text(creds.to_json(), encoding="utf-8")
        print(f"  -> Token salvo em: {token_path}")

    service = build("youtube", "v3", credentials=creds)

    try:
        ch_resp = service.channels().list(part="snippet", mine=True).execute()
        items = ch_resp.get("items", [])
        if items:
            yt_title = items[0]["snippet"]["title"]
            yt_custom = items[0]["snippet"].get("customUrl", "")
            print(f"  -> Conectado ao canal do YouTube: {yt_title} {f'({yt_custom})' if yt_custom else ''}")
    except Exception:
        pass

    return service


def resolve_video_folder_or_mp4(target: str | Path | None, channel_key: str) -> tuple[Path, Path]:
    """Localiza o `video_final.mp4` e sua pasta de trabalho (ou pega o último vídeo gerado do canal se None)."""
    profile = get_channel(channel_key)

    if target:
        p = Path(target)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        if p.is_file() and p.suffix.lower() == ".mp4":
            return p, p.parent
        if p.is_dir():
            mp4 = p / "video_final.mp4"
            if not mp4.exists():
                raise FileNotFoundError(f"Arquivo video_final.mp4 não encontrado dentro de: {p}")
            return mp4, p
        raise FileNotFoundError(f"Caminho de vídeo não encontrado: {p}")

    # Sem caminho explícito: pega o vídeo mais recente da pasta do canal!
    candidates = sorted(
        profile.output_dir.glob("*/video_final.mp4"),
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"Nenhum video_final.mp4 encontrado em {profile.output_dir}")
    latest = candidates[0]
    return latest, latest.parent


def _build_youtube_metadata(work_dir: Path, channel_key: str) -> tuple[str, str, list[str], bool]:
    """Monta Título, Descrição (com capítulos se modo longo) e Tags; retorna também `is_long`."""
    profile = get_channel(channel_key)
    manifest_file = work_dir / "project_manifest.json"
    if manifest_file.exists():
        from src.project_manifest import ProjectManifest

        manifest = ProjectManifest.load(manifest_file)
        if manifest.video_config.mode == "long":
            raw_title = (manifest.video_config.youtube_title or manifest.title or work_dir.name).strip()
            title = raw_title.replace("#shorts", "").strip()[:100]
            hashtags = [
                h for h in (manifest.video_config.hashtags or profile.long_default_hashtags)
                if h.lower() != "#shorts"
            ]
            chapters_block = manifest.format_youtube_chapters()
            caption = (manifest.video_config.caption_text or "").strip()
            tags_line = " ".join(hashtags)
            description = f"{caption}\n\nCapítulos:\n{chapters_block}\n\n{tags_line}".strip()
            clean_tags = [h.lstrip("#") for h in hashtags if h.lstrip("#")]
            return title, description, clean_tags[:15], True

    script_file = work_dir / "script.json"

    if script_file.exists():
        data = json.loads(script_file.read_text(encoding="utf-8"))
        raw_title = str(data.get("youtube_title") or data.get("hook_title_pt") or "História Real").strip()
        caption = str(data.get("caption_text") or "").strip()
        hashtags = [str(h).strip() for h in data.get("hashtags", profile.default_hashtags) if str(h).strip()]
    else:
        raw_title = work_dir.name[:60]
        caption = f"O que você faria nessa situação? Comente! ({profile.handle})"
        hashtags = list(profile.default_hashtags)

    if "#shorts" not in raw_title.lower():
        max_base = 100 - len(" #shorts")
        title = f"{raw_title[:max_base].rstrip()} #shorts"
    else:
        title = raw_title[:100]

    tags_line = " ".join(hashtags)
    description = f"{caption}\n\n{tags_line}".strip()
    clean_tags = [h.lstrip("#") for h in hashtags if h.lstrip("#")]
    if "shorts" not in [t.lower() for t in clean_tags]:
        clean_tags.append("shorts")

    return title, description, clean_tags[:15], False


def upload_short_to_youtube(
    channel_key: str = "terror",
    target_path: str | Path | None = None,
    privacy_status: str = "public",
    force_upload: bool = False,
    force_reauth: bool = False,
) -> dict[str, Any]:
    """Faz upload resumível de um vídeo 9:16 para o YouTube Shorts via API oficial."""
    from googleapiclient.http import MediaFileUpload

    video_mp4, work_dir = resolve_video_folder_or_mp4(target_path, channel_key)
    receipt_path = work_dir / "youtube_upload.json"

    if receipt_path.exists() and not force_upload:
        existing = json.loads(receipt_path.read_text(encoding="utf-8"))
        print(
            f"\n[Aviso] Este vídeo já foi enviado anteriormente: {existing.get('shorts_url')}\n"
            "Use --force-upload caso queira enviar uma nova cópia."
        )
        return existing

    title, description, tags, is_long = _build_youtube_metadata(work_dir, channel_key)
    category_id = "24"  # Entertainment (ideal para histórias/animações e terror no Brasil)

    label = "YOUTUBE LONG-FORM (16:9)" if is_long else "YOUTUBE SHORTS"
    print(f"\n=== UPLOAD {label} ({channel_key.upper()}) ===")
    print(f"Arquivo   : {video_mp4}")
    print(f"Título    : {title}")
    print(f"Visibil.  : {privacy_status}")

    service = get_authenticated_youtube_service(channel_key, force_reauth=force_reauth)

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "pt-BR",
            "defaultAudioLanguage": "pt-BR",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(video_mp4),
        mimetype="video/mp4",
        chunksize=4 * 1024 * 1024,
        resumable=True,
    )

    request = service.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    print("[YouTube API] Enviando arquivo MP4...")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"  -> Progresso do upload: {pct}%")

    video_id = response["id"]
    shorts_url = f"https://www.youtube.com/shorts/{video_id}"
    watch_url = f"https://www.youtube.com/watch?v={video_id}"

    receipt = {
        "video_id": video_id,
        "mode": "long" if is_long else "short",
        "shorts_url": shorts_url,
        "watch_url": watch_url,
        "channel_key": channel_key,
        "title": title,
        "privacy_status": privacy_status,
        "uploaded_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n===========================================================")
    if is_long:
        print("VÍDEO LONGO PUBLICADO NO YOUTUBE COM SUCESSO!")
        print(f"Link Watch  : {watch_url}")
    else:
        print("SHORT PUBLICADO NO YOUTUBE COM SUCESSO!")
        print(f"Link Shorts : {shorts_url}")
    print(f"Video ID    : {video_id} ({privacy_status})")
    print(f"Comprovante : {receipt_path}")
    print("===========================================================")
    return receipt


upload_video_to_youtube = upload_short_to_youtube
