"""Gerador e validador automático de rigs/props 3D sob demanda (`dynamic_rig_builder.py`).

Fluxo integrado:
1. `find_missing_assets`: identifica props, objetos-chave ou criaturas específicas exigidos pelo roteiro
   que ainda não existem nos catálogos nativos (`PropFactory3D` / `EntityFactory3D`) nem em `src/generated_assets/`.
2. Geração de módulo Python isolado em `src/generated_assets/<asset_id>.py` seguindo o layout de vértices
   `(x, y, z, nx, ny, nz, r, g, b, emissive)` float32, flatShading, escala em metros, origem `y=0`,
   pivôs articulados e método `update(t, action)` — via Gemini (usando exemplos reais das fábricas) ou
   síntese procedural local quando sem API key.
3. Sandbox & Auto-Correção: valida sintaxe (`ast.parse`), segurança AST, instanciação e `update(0.5, "idle")`;
   em caso de erro no código do LLM, envia o traceback para 1 tentativa de autocorreção antes do fallback nativo.
"""

from __future__ import annotations

import ast
import json
import re
import textwrap
import traceback
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from src.asset_registry import (
    GENERATED_ASSETS_DIR,
    NATIVE_ENTITY_SET,
    NATIVE_PROP_SET,
    AssetRegistry,
)
from src.config import GEMINI_API_KEY, GEMINI_MODEL
from src.story_adapter import AdaptedScript

BASE_SRC_DIR = Path(__file__).resolve().parent

_ALLOWED_IMPORT_ROOTS = frozenset({"__future__", "math", "numpy", "typing", "dataclasses", "src"})
_FORBIDDEN_CALLS = frozenset({"eval", "exec", "compile", "open", "__import__", "breakpoint", "input"})


@dataclass
class MissingAssetSpec:
    asset_id: str
    kind: str  # "prop" | "entity"
    label_pt: str
    description: str
    fallback_native: str
    biome_tags: list[str] = field(default_factory=list)
    scene_indices: list[int] = field(default_factory=list)


@dataclass
class SynthesizedAssetInfo:
    asset_id: str
    kind: str
    module_path: str
    source_mode: str  # "llm" | "llm_retry" | "procedural"
    validation_ok: bool
    vertex_count: int
    parts_count: int
    fallback_native: str
    error: str = ""


@dataclass
class AssetSyncReport:
    reused_native: list[str] = field(default_factory=list)
    reused_generated: list[str] = field(default_factory=list)
    newly_synthesized: list[SynthesizedAssetInfo] = field(default_factory=list)
    fallbacks_used: list[dict[str, str]] = field(default_factory=list)


# Catálogo semântico de arquétipos específicos não cobertos pelo PropFactory3D / EntityFactory3D nativos
_NOVEL_ASSET_PATTERNS: tuple[tuple[re.Pattern[str], dict[str, Any]], ...] = (
    (
        re.compile(r"\b(?:rel[óo]gio\s+de\s+p[êe]ndulo|rel[óo]gio\s+antigo\s+de\s+p[êe]ndulo|rel[óo]gio\s+de\s+parede\s+antigo|grandfather\s+clock|p[êe]ndulo\s+do\s+rel[óo]gio)\b", re.I),
        {
            "asset_id": "grandfather_clock",
            "kind": "prop",
            "label_pt": "Relógio de Pêndulo Antigo",
            "description": "Tall antique wooden grandfather clock (2.1m tall) with swinging brass pendulum, pale clock face, and articulated hands.",
            "fallback_native": "wall_mirror",
            "biome_tags": ["living_room_cozy", "home_hallway", "attic_or_storage", "bedroom_night"],
        },
    ),
    (
        re.compile(r"\b(?:homem[\s-]mariposa|criatura\s+alada|asas\s+(?:negras|escuras|enormes)|mothman|mariposa\s+gigante)\b", re.I),
        {
            "asset_id": "mothman_winged",
            "kind": "entity",
            "label_pt": "Criatura Alada de Olhos Vermelhos",
            "description": "Tall dark winged cryptid entity (2.2m tall) with articulated folded/flapping moth wings and bright glowing red eyes.",
            "fallback_native": "skinwalker_biped",
            "biome_tags": ["forest_trail_night", "empty_highway", "campsite_forest"],
        },
    ),
    (
        re.compile(r"\b(?:boneca\s+de\s+porcelana|boneca\s+antiga|boneca\s+macabra|porcelain\s+doll)\b", re.I),
        {
            "asset_id": "porcelain_doll",
            "kind": "prop",
            "label_pt": "Boneca de Porcelana",
            "description": "Creepy vintage porcelain doll (0.55m tall) with dark dress, pale articulated head that tilts slowly, and glassy eyes.",
            "fallback_native": "rocking_chair",
            "biome_tags": ["bedroom_night", "attic_or_storage", "living_room_cozy"],
        },
    ),
    (
        re.compile(r"\b(?:caixinha\s+de\s+m[úu]sica|caixa\s+de\s+m[úu]sica|music\s+box)\b", re.I),
        {
            "asset_id": "antique_music_box",
            "kind": "prop",
            "label_pt": "Caixinha de Música Antiga",
            "description": "Ornate antique wooden music box (0.35m wide) with hinged opening lid, brass crank, and spinning internal cylinder.",
            "fallback_native": "table_lamp",
            "biome_tags": ["bedroom_night", "attic_or_storage", "living_room_cozy"],
        },
    ),
    (
        re.compile(r"\b(?:espantalho|scarecrow)\b", re.I),
        {
            "asset_id": "scarecrow_effigy",
            "kind": "entity",
            "label_pt": "Espantalho Sinistro",
            "description": "Tall crooked scarecrow figure (2.05m tall) on wooden crossbeam with sackcloth head, glowing eyes, and swaying straw arms.",
            "fallback_native": "hooded_stalker",
            "biome_tags": ["forest_trail_night", "backyard_firepit", "empty_highway"],
        },
    ),
    (
        re.compile(r"\b(?:po[çc]o\s+de\s+pedra|po[çc]o\s+antigo|po[çc]o\s+abandonado|stone\s+well)\b", re.I),
        {
            "asset_id": "stone_well",
            "kind": "prop",
            "label_pt": "Poço de Pedra Antigo",
            "description": "Low-poly stone water well (1.9m tall) with circular stone wall, timber roof beams, and swaying rope bucket.",
            "fallback_native": "boulder_cluster",
            "biome_tags": ["backyard_firepit", "forest_trail_night", "campsite_forest"],
        },
    ),
    (
        re.compile(r"\b(?:cadeira\s+de\s+rodas|wheelchair)\b", re.I),
        {
            "asset_id": "rusty_wheelchair",
            "kind": "prop",
            "label_pt": "Cadeira de Rodas Enferrujada",
            "description": "Rusty hospital wheelchair (1.05m tall) with two large spoked wheels, handles, and subtle rolling/rocking motion.",
            "fallback_native": "rocking_chair",
            "biome_tags": ["night_shift_facility", "commercial_hallway", "attic_or_storage", "home_hallway"],
        },
    ),
    (
        re.compile(r"\b(?:lampi[ãa]o|lanterna\s+a\s+[óo]leo|lamparina|oil\s+lantern)\b", re.I),
        {
            "asset_id": "oil_lantern",
            "kind": "prop",
            "label_pt": "Lampião Antigo",
            "description": "Brass oil lantern (0.42m tall) with swinging handle and warm flickering emissive glass flame core.",
            "fallback_native": "table_lamp",
            "biome_tags": ["forest_trail_night", "campsite_forest", "attic_or_storage", "front_porch_night"],
        },
    ),
    (
        re.compile(r"\b(?:altar\s+de\s+velas|altar\s+macabro|velas\s+rituais|ritual\s+altar)\b", re.I),
        {
            "asset_id": "ritual_altar",
            "kind": "prop",
            "label_pt": "Altar com Velas",
            "description": "Dark stone/wood ritual altar (1.1m tall) with flickering wax candles and subtle ominous glow.",
            "fallback_native": "table_lamp",
            "biome_tags": ["attic_or_storage", "forest_trail_night", "abandoned_house"],
        },
    ),
    (
        re.compile(r"\b(?:totem\s+de\s+cr[âa]nio|cr[âa]nio\s+de\s+cervo|deer\s+skull)\b", re.I),
        {
            "asset_id": "deer_skull_totem",
            "kind": "prop",
            "label_pt": "Totem de Crânio com Galhadas",
            "description": "Wooden forest totem pole (1.85m tall) topped with a pale deer skull and branching antlers.",
            "fallback_native": "dead_tree",
            "biome_tags": ["forest_trail_night", "campsite_forest"],
        },
    ),
    (
        re.compile(r"\b(?:sino\s+de\s+ferro|sino\s+antigo|church\s+bell)\b", re.I),
        {
            "asset_id": "church_bell",
            "kind": "prop",
            "label_pt": "Sino de Ferro",
            "description": "Suspended weathered iron bell on timber frame with articulated swinging clapper and bell body.",
            "fallback_native": "ceiling_pull_bulb",
            "biome_tags": ["front_porch_night", "forest_trail_night", "attic_or_storage"],
        },
    ),
)


def _slug_asset_id(raw: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_]+", "_", (raw or "").strip().lower()).strip("_")
    return clean[:42] or "custom_prop_3d"


def find_missing_assets_for_scenes(
    scenes: list[Any],
    directives: list[dict] | None = None,
    registry: AssetRegistry | None = None,
) -> list[MissingAssetSpec]:
    """Identifica props ou entidades específicos em qualquer lista de cenas (`SceneSpec` ou `LongSceneSpec`)."""
    reg = registry or AssetRegistry()
    found: dict[str, MissingAssetSpec] = {}

    def _scene_meta(idx_0: int, sc: Any) -> dict:
        if directives and idx_0 < len(directives) and isinstance(directives[idx_0], dict):
            return directives[idx_0]
        cfg = getattr(sc, "shot_config", None)
        if isinstance(cfg, dict):
            return cfg
        return {
            "location_context": getattr(sc, "location_context", "living_room_cozy"),
            "required_props": getattr(sc, "required_props", []) or [],
            "focus_prop": getattr(sc, "focus_prop", ""),
            "characters": getattr(sc, "characters", []) or [],
        }

    # 1. Verifica metadados já planejados por IDs desconhecidos
    for idx, sc in enumerate(scenes, start=1):
        meta = _scene_meta(idx - 1, sc)
        narr = str(getattr(sc, "narration", "") or "")
        for p_id in list(meta.get("required_props") or []) + ([meta.get("focus_prop")] if meta.get("focus_prop") else []):
            pid = str(p_id or "").strip()
            if not pid:
                continue
            if not reg.has_asset(pid):
                sid = _slug_asset_id(pid)
                if sid not in found:
                    found[sid] = MissingAssetSpec(
                        asset_id=sid,
                        kind="prop",
                        label_pt=sid.replace("_", " ").title(),
                        description=f"Low-poly 3D prop '{sid}' referenced in scene narration: {narr[:120]}",
                        fallback_native="cardboard_box_stack",
                        biome_tags=[str(meta.get("location_context", "living_room_cozy"))],
                        scene_indices=[idx],
                    )
                elif idx not in found[sid].scene_indices:
                    found[sid].scene_indices.append(idx)

        for ch in meta.get("characters") or []:
            if not isinstance(ch, dict):
                continue
            ctype = str(ch.get("type", "") or "").strip()
            if ctype and not reg.has_asset(ctype):
                sid = _slug_asset_id(ctype)
                if sid not in found:
                    found[sid] = MissingAssetSpec(
                        asset_id=sid,
                        kind="entity",
                        label_pt=sid.replace("_", " ").title(),
                        description=f"Articulated low-poly 3D horror entity '{sid}' referenced in scene: {narr[:120]}",
                        fallback_native="shadow_person",
                        biome_tags=[str(meta.get("location_context", "forest_trail_night"))],
                        scene_indices=[idx],
                    )
                elif idx not in found[sid].scene_indices:
                    found[sid].scene_indices.append(idx)

    # 2. Varredura semântica nas narrações por objetos/criaturas específicos não presentes no catálogo nativo
    for idx, sc in enumerate(scenes, start=1):
        narr = str(getattr(sc, "narration", "") or "")
        for pat, info in _NOVEL_ASSET_PATTERNS:
            if pat.search(narr):
                aid = str(info["asset_id"])
                if not reg.has_asset(aid):
                    if aid not in found:
                        found[aid] = MissingAssetSpec(
                            asset_id=aid,
                            kind=str(info["kind"]),
                            label_pt=str(info["label_pt"]),
                            description=str(info["description"]),
                            fallback_native=str(info["fallback_native"]),
                            biome_tags=list(info["biome_tags"]),
                            scene_indices=[idx],
                        )
                    elif idx not in found[aid].scene_indices:
                        found[aid].scene_indices.append(idx)

    # 3. Se houver GEMINI_API_KEY e ainda faltarem detecções de roteiro complexo, consulta LLM (opcional)
    if GEMINI_API_KEY and not found:
        try:
            llm_specs = _detect_missing_assets_with_gemini_scenes(scenes, reg)
            for sp in llm_specs:
                if not reg.has_asset(sp.asset_id) and sp.asset_id not in found:
                    found[sp.asset_id] = sp
        except Exception:
            pass

    return list(found.values())


def find_missing_assets(
    script: AdaptedScript,
    directives: list[dict] | None = None,
    registry: AssetRegistry | None = None,
) -> list[MissingAssetSpec]:
    """Identifica props ou entidades específicos do roteiro que ainda não existem no catálogo nativo nem gerado."""
    return find_missing_assets_for_scenes(script.scenes, directives=directives, registry=registry)


def _detect_missing_assets_with_gemini_scenes(
    scenes: list[Any],
    registry: AssetRegistry,
) -> list[MissingAssetSpec]:
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    existing_props = sorted(NATIVE_PROP_SET | set(registry.list_generated_assets("prop").keys()))
    existing_entities = sorted(NATIVE_ENTITY_SET | set(registry.list_generated_assets("entity").keys()))
    scene_lines = "\n".join(
        f"Cena {getattr(sc, 'index', None) or getattr(sc, 'scene_id', idx)}: {getattr(sc, 'narration', '')}"
        for idx, sc in enumerate(scenes, start=1)
    )

    prompt = (
        f"Roteiro:\n{scene_lines}\n\n"
        f"Props já existentes: {', '.join(existing_props)}\n"
        f"Entidades já existentes: {', '.join(existing_entities)}\n\n"
        "Liste no máximo 2 ativos visuais (props específicos ou criaturas únicas) indispensáveis à história "
        "que NÃO estejam nas listas acima. Se todos já existirem, retorne {\"missing\": []}.\n"
        'Schema JSON: {"missing": [{"asset_id": "snake_case_en", "kind": "prop|entity", '
        '"label_pt": "Nome PT", "description": "Visual description in English (meters, colors, parts)", '
        '"fallback_native": "closest_existing_id", "scene_indices": [1]}]}'
    )
    resp = _call_gemini_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
        ),
        model=_cfg.GEMINI_MODEL,
        api_key=_cfg.GEMINI_API_KEY,
    )
    data = json.loads(resp.text or "{}")
    out: list[MissingAssetSpec] = []
    for item in data.get("missing") or []:
        if not isinstance(item, dict):
            continue
        aid = _slug_asset_id(str(item.get("asset_id", "")))
        kind = "entity" if str(item.get("kind", "prop")).lower() == "entity" else "prop"
        fb = str(item.get("fallback_native") or ("shadow_person" if kind == "entity" else "cardboard_box_stack"))
        if kind == "entity" and fb not in NATIVE_ENTITY_SET:
            fb = "shadow_person"
        if kind == "prop" and fb not in NATIVE_PROP_SET:
            fb = "cardboard_box_stack"
        idxs = [int(i) for i in (item.get("scene_indices") or [1]) if isinstance(i, int)]
        out.append(
            MissingAssetSpec(
                asset_id=aid,
                kind=kind,
                label_pt=str(item.get("label_pt") or aid),
                description=str(item.get("description") or aid),
                fallback_native=fb,
                scene_indices=idxs or [1],
            )
        )
    return out[:2]


def _extract_factory_references() -> tuple[str, str]:
    """Lê trechos reais de prop_factory_3d.py e entity_factory_3d.py como referência para o LLM."""
    prop_snippet = ""
    ent_snippet = ""
    try:
        prop_lines = (BASE_SRC_DIR / "prop_factory_3d.py").read_text(encoding="utf-8").splitlines()
        prop_snippet = "\n".join(prop_lines[360:425])
    except Exception:
        pass
    try:
        ent_lines = (BASE_SRC_DIR / "entity_factory_3d.py").read_text(encoding="utf-8").splitlines()
        ent_snippet = "\n".join(ent_lines[195:260])
    except Exception:
        pass
    return prop_snippet, ent_snippet


def _check_ast_safety(tree: ast.AST) -> str | None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in _ALLOWED_IMPORT_ROOTS:
                    return f"Import não permitido no sandbox: '{alias.name}'"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod not in _ALLOWED_IMPORT_ROOTS:
                return f"ImportFrom não permitido no sandbox: '{node.module}'"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_CALLS:
                return f"Chamada bloqueada no sandbox: '{node.func.id}()'"
    return None


def validate_generated_asset_code(code: str, asset_id: str) -> tuple[bool, dict[str, int], str]:
    """Valida sintaxe (ast.parse), segurança, instanciação, geometria float32 e `update(0.5, 'idle')`."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, {}, f"SyntaxError: {exc}"

    sec_err = _check_ast_safety(tree)
    if sec_err:
        return False, {}, f"SecurityError: {sec_err}"

    try:
        mod = types.ModuleType(f"sandbox_{asset_id}")
        exec(compile(tree, filename=f"<generated:{asset_id}>", mode="exec"), mod.__dict__)
        cls = getattr(mod, "GeneratedAsset", None)
        if cls is None:
            return False, {}, "Módulo gerado não define classe 'GeneratedAsset'."

        inst = cls(scale=1.0, seed=0)
        parts = getattr(inst, "parts", None)
        if not isinstance(parts, dict) or not parts:
            return False, {}, "'GeneratedAsset.parts' deve ser um dict não vazio."

        def _world_pivot_y(pname: str, seen: set[str] | None = None) -> float:
            visited = seen or set()
            if pname in visited or pname not in parts:
                return 0.0
            visited.add(pname)
            pd = parts[pname]
            py = float((pd.get("pivot") or (0.0, 0.0, 0.0))[1])
            par = pd.get("parent")
            return py + (_world_pivot_y(str(par), visited) if par else 0.0)

        total_verts = 0
        min_y = float("inf")
        for p_name, p_data in parts.items():
            if not isinstance(p_data, dict) or "verts" not in p_data:
                return False, {}, f"Parte '{p_name}' sem campo 'verts'."
            verts = np.asarray(p_data["verts"], dtype=np.float32)
            if verts.ndim != 2 or verts.shape[1] != 10:
                return False, {}, f"Parte '{p_name}' deve ter shape (N, 10), obtido {verts.shape}."
            if verts.shape[0] == 0 or verts.shape[0] % 3 != 0:
                return False, {}, f"Parte '{p_name}' possui {verts.shape[0]} vértices (deve ser >0 e múltiplo de 3)."
            if not np.all(np.isfinite(verts)):
                return False, {}, f"Parte '{p_name}' contém NaN ou Inf."
            piv_y = _world_pivot_y(str(p_name))
            part_min_y = float(np.min(verts[:, 1])) + piv_y
            min_y = min(min_y, part_min_y)
            total_verts += int(verts.shape[0])

        if min_y < -0.35:
            return False, {}, f"Origem Y inválida (min_y={min_y:.3f}; esperado próximo de y=0)."

        for action_name in ("idle", "active"):
            res = inst.update(0.5 if action_name == "idle" else 1.2, action_name)
            if not isinstance(res, dict):
                return False, {}, f"update(t, '{action_name}') deve retornar dict."
            for vec_key in ("pos", "rot"):
                if vec_key in res:
                    arr = np.asarray(res[vec_key], dtype=np.float32)
                    if arr.shape != (3,) or not np.all(np.isfinite(arr)):
                        return False, {}, f"Campo '{vec_key}' inválido em update(): {res[vec_key]}"

        return True, {"vertex_count": total_verts, "parts_count": len(parts)}, ""
    except Exception:
        return False, {}, traceback.format_exc()


def _strip_code_fences(raw: str) -> str:
    txt = (raw or "").strip()
    m = re.search(r"```(?:python)?\s*\n(.*?)```", txt, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return txt


def _generate_code_with_gemini(
    spec: MissingAssetSpec,
    previous_error: str = "",
    previous_code: str = "",
) -> str:
    from google.genai import types
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    prop_ref, ent_ref = _extract_factory_references()

    sys_inst = (
        "Você é um Engenheiro de Gráficos 3D Python (ModernGL + NumPy).\n"
        "Gere APENAS código Python limpo (sem markdown) implementando um ativo 3D Low-Poly PS1 flat-shaded.\n"
        "REGRAS OBRIGATÓRIAS:\n"
        "1. Use `from src.prop_factory_3d import PropMeshBuilder` para construir triângulos `(x,y,z,nx,ny,nz,r,g,b,emissive)`.\n"
        "2. Escala real em metros, origem na base `y = 0` (`+Y` para cima, `-Z` para frente).\n"
        "3. Defina `ASSET_ID`, `ASSET_KIND`, `FALLBACK_NATIVE` e `class GeneratedAsset`:\n"
        "   - `__init__(self, scale: float = 1.0, seed: int = 0)` preenche `self.is_emissive: bool`, `self.light_color: tuple`, e\n"
        "     `self.parts: dict[str, dict]` onde cada valor é `{'verts': np.ndarray (N,10) float32, 'pivot': (x,y,z), 'parent': None|str, 'is_emissive': bool, 'is_eye': bool}`.\n"
        "   - `update(self, t: float, action: str = 'idle') -> dict` retorna `{'pos': (0,0,0), 'rot': (0,0,0), 'emissive_mult': 1.0, 'part_transforms': {part_name: {'pos': (dx,dy,dz), 'rot': (rx,ry,rz), 'emissive_mult': 1.0}}}`.\n"
        "4. PROIBIDO importar os/sys/subprocess/requests/open/eval/exec. Apenas math, numpy, src.prop_factory_3d.\n"
    )

    retry_block = ""
    if previous_error:
        retry_block = (
            f"\n\nO CÓDIGO ANTERIOR FALHOU NA VALIDAÇÃO SANDBOX:\n{previous_error[-1200:]}\n"
            f"Código anterior:\n{previous_code[:2200]}\nCorrija o erro mantendo toda a especificação."
        )

    prompt = (
        f"Crie o módulo para:\n"
        f"- ASSET_ID = '{spec.asset_id}'\n"
        f"- ASSET_KIND = '{spec.kind}'\n"
        f"- FALLBACK_NATIVE = '{spec.fallback_native}'\n"
        f"- Descrição: {spec.description}\n\n"
        f"Exemplo real de PropFactory3D:\n{prop_ref}\n\n"
        f"Exemplo real de EntityFactory3D:\n{ent_ref}\n"
        f"{retry_block}"
    )

    resp = _call_gemini_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=sys_inst,
            temperature=0.25,
        ),
        model=_cfg.GEMINI_MODEL,
        api_key=_cfg.GEMINI_API_KEY,
    )
    return _strip_code_fences(resp.text or "")


def _generate_procedural_asset_code(spec: MissingAssetSpec) -> str:
    """Sintetizador procedural local de alta precisão (mesma spec moderngl/PropMeshBuilder)."""
    aid = spec.asset_id

    if aid == "grandfather_clock":
        return textwrap.dedent('''\
            """Prop 3D gerado automaticamente: Relógio de Pêndulo Antigo (`grandfather_clock`)."""

            from __future__ import annotations

            import math
            import numpy as np
            from src.prop_factory_3d import PropMeshBuilder

            ASSET_ID = "grandfather_clock"
            ASSET_KIND = "prop"
            FALLBACK_NATIVE = "wall_mirror"


            class GeneratedAsset:
                """Relógio de pêndulo antigo (2.15m) com caixa em madeira, mostrador emissivo e pêndulo articulado."""

                def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
                    s = max(0.35, float(scale))
                    self.scale = s
                    self.seed = int(seed)
                    self.is_emissive = True
                    self.light_color = (0.95, 0.82, 0.56)

                    wood_dark = (0.18, 0.11, 0.07)
                    wood_mid = (0.26, 0.16, 0.10)
                    brass = (0.78, 0.62, 0.24)
                    dial_col = (0.86, 0.82, 0.72)

                    body = PropMeshBuilder()
                    # Base e coluna vertical (origem y=0)
                    body.add_box((0.0, 0.16 * s, 0.0), (0.64 * s, 0.32 * s, 0.44 * s), wood_dark)
                    body.add_box((-0.23 * s, 0.96 * s, -0.02 * s), (0.14 * s, 1.32 * s, 0.36 * s), wood_mid)
                    body.add_box((0.23 * s, 0.96 * s, -0.02 * s), (0.14 * s, 1.32 * s, 0.36 * s), wood_mid)
                    body.add_box((0.0, 0.96 * s, -0.17 * s), (0.52 * s, 1.32 * s, 0.06 * s), wood_dark)
                    # Caixa superior do mostrador e topo arqueado
                    body.add_box((0.0, 1.78 * s, 0.0), (0.60 * s, 0.48 * s, 0.42 * s), wood_mid)
                    body.add_cone_frustum((0.0, 2.02 * s, 0.0), 0.32 * s, 0.10 * s, 0.20 * s, 6, wood_dark)
                    # Mostrador claro levemente emissivo
                    body.add_box((0.0, 1.78 * s, 0.215 * s), (0.38 * s, 0.36 * s, 0.02 * s), dial_col, emissive=0.55)
                    # Ponteiro das horas fixo / base central
                    body.add_box((0.04 * s, 1.79 * s, 0.232 * s), (0.11 * s, 0.022 * s, 0.015 * s), (0.08, 0.08, 0.09))

                    pendulum = PropMeshBuilder()
                    # Pivô no topo do compartimento interno (y = 1.44*s), haste desce até -0.82*s
                    pendulum.add_box((0.0, -0.38 * s, 0.0), (0.025 * s, 0.76 * s, 0.02 * s), brass)
                    pendulum.add_cone_frustum((0.0, -0.86 * s, 0.0), 0.11 * s, 0.11 * s, 0.04 * s, 8, brass, cap_bottom=True)

                    minute_hand = PropMeshBuilder()
                    minute_hand.add_box((0.0, 0.065 * s, 0.0), (0.018 * s, 0.14 * s, 0.012 * s), (0.05, 0.05, 0.06))

                    self.parts = {
                        "cabinet": {
                            "verts": body.build_array(),
                            "pivot": (0.0, 0.0, 0.0),
                            "parent": None,
                            "is_emissive": False,
                            "is_eye": False,
                        },
                        "pendulum": {
                            "verts": pendulum.build_array(),
                            "pivot": (0.0, 1.44 * s, 0.04 * s),
                            "parent": "cabinet",
                            "is_emissive": False,
                            "is_eye": False,
                        },
                        "minute_hand": {
                            "verts": minute_hand.build_array(),
                            "pivot": (0.0, 1.78 * s, 0.236 * s),
                            "parent": "cabinet",
                            "is_emissive": False,
                            "is_eye": False,
                        },
                    }

                def update(self, t: float, action: str = "idle") -> dict:
                    speed = 3.8 if action in ("vibrate_shake", "active", "power_on_flicker") else 2.2
                    amp = 0.24 if action in ("vibrate_shake", "active") else 0.16
                    swing_z = math.sin(t * speed) * amp
                    jitter = math.sin(t * 28.0) * 0.012 if action == "vibrate_shake" else 0.0
                    hand_rot = -(t * 1.1) % (2.0 * math.pi)
                    em = 1.15 + 0.35 * math.sin(t * 14.0) if action in ("power_on_flicker", "active") else 0.72
                    return {
                        "pos": (jitter, 0.0, 0.0),
                        "rot": (0.0, 0.0, 0.0),
                        "emissive_mult": em,
                        "part_transforms": {
                            "cabinet": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0), "emissive_mult": em},
                            "pendulum": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, swing_z), "emissive_mult": 1.0},
                            "minute_hand": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, hand_rot), "emissive_mult": 1.0},
                        },
                    }
        ''')

    if aid == "mothman_winged":
        return textwrap.dedent('''\
            """Entidade 3D gerada automaticamente: Criatura Alada (`mothman_winged`)."""

            from __future__ import annotations

            import math
            import numpy as np
            from src.prop_factory_3d import PropMeshBuilder

            ASSET_ID = "mothman_winged"
            ASSET_KIND = "entity"
            FALLBACK_NATIVE = "skinwalker_biped"


            class GeneratedAsset:
                """Criptídeo alado noturno (2.2m) com asas articuladas, antenas e olhos vermelhos emissivos."""

                def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
                    s = max(0.5, float(scale))
                    self.scale = s
                    self.seed = int(seed)
                    self.is_emissive = True
                    self.light_color = (1.0, 0.16, 0.12)

                    dark_chitin = (0.06, 0.06, 0.08)
                    wing_dark = (0.11, 0.10, 0.13)
                    eye_red = (1.0, 0.14, 0.10)

                    pelvis_mb = PropMeshBuilder()
                    pelvis_mb.add_box((0.0, 0.0, 0.0), (0.36 * s, 0.20 * s, 0.22 * s), dark_chitin)

                    torso_mb = PropMeshBuilder()
                    torso_mb.add_box((0.0, 0.36 * s, 0.0), (0.48 * s, 0.72 * s, 0.26 * s), dark_chitin)

                    head_mb = PropMeshBuilder()
                    head_mb.add_box((0.0, 0.15 * s, 0.0), (0.28 * s, 0.30 * s, 0.26 * s), dark_chitin)
                    # Olhos grandes vermelhos voltados para -Z (convenção CharacterRig3D)
                    head_mb.add_box((-0.072 * s, 0.17 * s, -0.135 * s), (0.075 * s, 0.055 * s, 0.03 * s), eye_red, emissive=1.0)
                    head_mb.add_box((0.072 * s, 0.17 * s, -0.135 * s), (0.075 * s, 0.055 * s, 0.03 * s), eye_red, emissive=1.0)
                    # Antenas
                    head_mb.add_box((-0.08 * s, 0.36 * s, -0.02 * s), (0.03 * s, 0.22 * s, 0.03 * s), wing_dark, tilt_z=0.35)
                    head_mb.add_box((0.08 * s, 0.36 * s, -0.02 * s), (0.03 * s, 0.22 * s, 0.03 * s), wing_dark, tilt_z=-0.35)

                    l_wing_mb = PropMeshBuilder()
                    l_wing_mb.add_box((-0.55 * s, 0.08 * s, 0.04 * s), (1.10 * s, 0.92 * s, 0.04 * s), wing_dark, tilt_z=0.14)
                    l_wing_mb.add_box((-0.95 * s, -0.22 * s, 0.06 * s), (0.56 * s, 0.58 * s, 0.03 * s), dark_chitin, tilt_z=-0.22)

                    r_wing_mb = PropMeshBuilder()
                    r_wing_mb.add_box((0.55 * s, 0.08 * s, 0.04 * s), (1.10 * s, 0.92 * s, 0.04 * s), wing_dark, tilt_z=-0.14)
                    r_wing_mb.add_box((0.95 * s, -0.22 * s, 0.06 * s), (0.56 * s, 0.58 * s, 0.03 * s), dark_chitin, tilt_z=0.22)

                    l_arm_mb = PropMeshBuilder()
                    l_arm_mb.add_box((0.0, -0.34 * s, 0.0), (0.10 * s, 0.68 * s, 0.10 * s), dark_chitin)
                    r_arm_mb = PropMeshBuilder()
                    r_arm_mb.add_box((0.0, -0.34 * s, 0.0), (0.10 * s, 0.68 * s, 0.10 * s), dark_chitin)

                    l_leg_mb = PropMeshBuilder()
                    l_leg_mb.add_box((0.0, -0.52 * s, 0.0), (0.13 * s, 1.04 * s, 0.14 * s), dark_chitin)
                    r_leg_mb = PropMeshBuilder()
                    r_leg_mb.add_box((0.0, -0.52 * s, 0.0), (0.13 * s, 1.04 * s, 0.14 * s), dark_chitin)

                    self.parts = {
                        "pelvis": {"verts": pelvis_mb.build_array(), "pivot": (0.0, 1.04 * s, 0.0), "parent": None, "is_emissive": False, "is_eye": False},
                        "torso": {"verts": torso_mb.build_array(), "pivot": (0.0, 0.10 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
                        "head": {"verts": head_mb.build_array(), "pivot": (0.0, 0.72 * s, 0.0), "parent": "torso", "is_emissive": True, "is_eye": True},
                        "l_wing": {"verts": l_wing_mb.build_array(), "pivot": (-0.22 * s, 0.56 * s, 0.12 * s), "parent": "torso", "is_emissive": False, "is_eye": False},
                        "r_wing": {"verts": r_wing_mb.build_array(), "pivot": (0.22 * s, 0.56 * s, 0.12 * s), "parent": "torso", "is_emissive": False, "is_eye": False},
                        "l_shoulder": {"verts": l_arm_mb.build_array(), "pivot": (-0.30 * s, 0.64 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False},
                        "r_shoulder": {"verts": r_arm_mb.build_array(), "pivot": (0.30 * s, 0.64 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False},
                        "l_hip": {"verts": l_leg_mb.build_array(), "pivot": (-0.12 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
                        "r_hip": {"verts": r_leg_mb.build_array(), "pivot": (0.12 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
                    }

                def update(self, t: float, action: str = "idle") -> dict:
                    flap = math.sin(t * (7.5 if action in ("sprint_charge", "active") else 2.6)) * 0.34
                    hover_y = 0.08 + 0.07 * math.sin(t * 2.1)
                    head_tilt = math.sin(t * 1.9) * 0.22
                    head_yaw = math.sin(t * 1.3) * 0.28
                    arm_sw = math.sin(t * 2.6) * 0.14
                    em = 1.45 if (4.42 <= (t % 6.0) <= 4.52) is False else 0.12
                    return {
                        "pos": (0.0, hover_y, 0.0),
                        "rot": (0.0, 0.0, 0.0),
                        "emissive_mult": em,
                        "part_transforms": {
                            "pelvis": {"pos": (0.0, hover_y, 0.0), "rot": (0.06, 0.0, 0.0), "emissive_mult": 1.0},
                            "torso": {"pos": (0.0, 0.0, 0.0), "rot": (0.08, 0.0, 0.0), "emissive_mult": 1.0},
                            "head": {"pos": (0.0, 0.0, 0.0), "rot": (0.04, head_yaw, head_tilt), "emissive_mult": em},
                            "l_wing": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, -0.35 - flap, 0.10), "emissive_mult": 1.0},
                            "r_wing": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.35 + flap, -0.10), "emissive_mult": 1.0},
                            "l_shoulder": {"pos": (0.0, 0.0, 0.0), "rot": (0.22 + arm_sw, 0.0, -0.12), "emissive_mult": 1.0},
                            "r_shoulder": {"pos": (0.0, 0.0, 0.0), "rot": (0.22 - arm_sw, 0.0, 0.12), "emissive_mult": 1.0},
                            "l_hip": {"pos": (0.0, 0.0, 0.0), "rot": (-0.12, 0.0, 0.0), "emissive_mult": 1.0},
                            "r_hip": {"pos": (0.0, 0.0, 0.0), "rot": (-0.12, 0.0, 0.0), "emissive_mult": 1.0},
                        },
                    }
        ''')

    # Gerador paramétrico geral para qualquer outro prop ou criatura inédito
    if spec.kind == "entity":
        return textwrap.dedent(f'''\
            """Entidade 3D gerada automaticamente: {spec.label_pt} (`{aid}`)."""

            from __future__ import annotations

            import math
            import numpy as np
            from src.prop_factory_3d import PropMeshBuilder

            ASSET_ID = "{aid}"
            ASSET_KIND = "entity"
            FALLBACK_NATIVE = "{spec.fallback_native}"


            class GeneratedAsset:
                """Entidade articulada procedural `{aid}` em escala real (origem y=0)."""

                def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
                    s = max(0.4, float(scale))
                    self.scale = s
                    self.seed = int(seed)
                    self.is_emissive = True
                    self.light_color = (1.0, 0.48, 0.20)
                    body_c = (0.10, 0.10, 0.12)
                    head_c = (0.72, 0.68, 0.64) if "doll" in ASSET_ID or "scarecrow" in ASSET_ID else (0.08, 0.08, 0.10)
                    eye_c = (1.0, 0.32, 0.14)

                    pelvis = PropMeshBuilder()
                    pelvis.add_box((0.0, 0.0, 0.0), (0.34 * s, 0.16 * s, 0.22 * s), body_c)
                    torso = PropMeshBuilder()
                    torso.add_box((0.0, 0.30 * s, 0.0), (0.42 * s, 0.60 * s, 0.24 * s), body_c)
                    head = PropMeshBuilder()
                    head.add_box((0.0, 0.14 * s, 0.0), (0.24 * s, 0.28 * s, 0.24 * s), head_c)
                    head.add_box((-0.055 * s, 0.15 * s, -0.125 * s), (0.045 * s, 0.032 * s, 0.02 * s), eye_c, emissive=1.0)
                    head.add_box((0.055 * s, 0.15 * s, -0.125 * s), (0.045 * s, 0.032 * s, 0.02 * s), eye_c, emissive=1.0)

                    l_arm = PropMeshBuilder()
                    l_arm.add_box((0.0, -0.28 * s, 0.0), (0.10 * s, 0.56 * s, 0.10 * s), body_c)
                    r_arm = PropMeshBuilder()
                    r_arm.add_box((0.0, -0.28 * s, 0.0), (0.10 * s, 0.56 * s, 0.10 * s), body_c)
                    l_leg = PropMeshBuilder()
                    l_leg.add_box((0.0, -0.46 * s, 0.0), (0.13 * s, 0.92 * s, 0.14 * s), body_c)
                    r_leg = PropMeshBuilder()
                    r_leg.add_box((0.0, -0.46 * s, 0.0), (0.13 * s, 0.92 * s, 0.14 * s), body_c)

                    self.parts = {{
                        "pelvis": {{"verts": pelvis.build_array(), "pivot": (0.0, 0.94 * s, 0.0), "parent": None, "is_emissive": False, "is_eye": False}},
                        "torso": {{"verts": torso.build_array(), "pivot": (0.0, 0.08 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False}},
                        "head": {{"verts": head.build_array(), "pivot": (0.0, 0.62 * s, 0.0), "parent": "torso", "is_emissive": True, "is_eye": True}},
                        "l_shoulder": {{"verts": l_arm.build_array(), "pivot": (-0.27 * s, 0.54 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False}},
                        "r_shoulder": {{"verts": r_arm.build_array(), "pivot": (0.27 * s, 0.54 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False}},
                        "l_hip": {{"verts": l_leg.build_array(), "pivot": (-0.11 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False}},
                        "r_hip": {{"verts": r_leg.build_array(), "pivot": (0.11 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False}},
                    }}

                def update(self, t: float, action: str = "idle") -> dict:
                    sway = math.sin(t * 2.1) * 0.12
                    head_tilt = math.sin(t * 3.1) * 0.24
                    return {{
                        "pos": (0.0, 0.0, 0.0),
                        "rot": (0.0, 0.0, 0.0),
                        "emissive_mult": 1.3,
                        "part_transforms": {{
                            "torso": {{"pos": (0.0, 0.0, 0.0), "rot": (0.05, sway * 0.4, 0.0), "emissive_mult": 1.0}},
                            "head": {{"pos": (0.0, 0.0, 0.0), "rot": (0.06, sway, head_tilt), "emissive_mult": 1.3}},
                            "l_shoulder": {{"pos": (0.0, 0.0, 0.0), "rot": (0.12 + sway, 0.0, -0.10), "emissive_mult": 1.0}},
                            "r_shoulder": {{"pos": (0.0, 0.0, 0.0), "rot": (0.12 - sway, 0.0, 0.10), "emissive_mult": 1.0}},
                        }},
                    }}
        ''')

    return textwrap.dedent(f'''\
        """Prop 3D gerado automaticamente: {spec.label_pt} (`{aid}`)."""

        from __future__ import annotations

        import math
        import numpy as np
        from src.prop_factory_3d import PropMeshBuilder

        ASSET_ID = "{aid}"
        ASSET_KIND = "prop"
        FALLBACK_NATIVE = "{spec.fallback_native}"


        class GeneratedAsset:
            """Prop articulado procedural `{aid}` com origem em y=0 e animação determinística."""

            def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
                s = max(0.35, float(scale))
                self.scale = s
                self.seed = int(seed)
                self.is_emissive = True
                self.light_color = (0.95, 0.78, 0.48)

                base_col = (0.24, 0.18, 0.13)
                accent_col = (0.58, 0.48, 0.28)
                glow_col = (0.98, 0.74, 0.36)

                base_mb = PropMeshBuilder()
                base_mb.add_box((0.0, 0.24 * s, 0.0), (0.52 * s, 0.48 * s, 0.46 * s), base_col)
                base_mb.add_box((0.0, 0.56 * s, 0.0), (0.40 * s, 0.24 * s, 0.36 * s), accent_col)

                moving_mb = PropMeshBuilder()
                moving_mb.add_box((0.0, 0.14 * s, 0.0), (0.34 * s, 0.28 * s, 0.30 * s), base_col)
                moving_mb.add_box((0.0, 0.16 * s, 0.16 * s), (0.14 * s, 0.14 * s, 0.03 * s), glow_col, emissive=0.9)

                self.parts = {{
                    "base": {{"verts": base_mb.build_array(), "pivot": (0.0, 0.0, 0.0), "parent": None, "is_emissive": False, "is_eye": False}},
                    "moving_part": {{"verts": moving_mb.build_array(), "pivot": (0.0, 0.68 * s, 0.0), "parent": "base", "is_emissive": True, "is_eye": False}},
                }}

            def update(self, t: float, action: str = "idle") -> dict:
                osc = math.sin(t * (5.2 if action != "idle" else 2.0)) * 0.18
                em = 0.85 + 0.35 * math.sin(t * 10.0)
                return {{
                    "pos": (0.0, 0.0, 0.0),
                    "rot": (0.0, 0.0, 0.0),
                    "emissive_mult": em,
                    "part_transforms": {{
                        "base": {{"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0), "emissive_mult": 1.0}},
                        "moving_part": {{"pos": (0.0, 0.0, 0.0), "rot": (osc * 0.5, osc, 0.0), "emissive_mult": em}},
                    }},
                }}
    ''')


def synthesize_missing_assets_for_scenes(
    scenes: list[Any],
    directives: list[dict] | None = None,
    registry: AssetRegistry | None = None,
) -> AssetSyncReport:
    """Sintetiza ativos ausentes em `src/generated_assets/`, valida em sandbox e injeta nas cenas/diretivas."""
    reg = registry or AssetRegistry()
    report = AssetSyncReport()

    reused_native_set: list[str] = []
    reused_gen_set: list[str] = []

    def _track_existing(aid: str) -> None:
        clean = (aid or "").strip()
        if not clean:
            return
        src = reg.resolve_source(clean)
        norm = reg.normalize_prop_id(clean)
        if src in ("native_prop", "native_entity"):
            name = norm if src == "native_prop" else clean
            if name not in reused_native_set:
                reused_native_set.append(name)
        elif src in ("generated_prop", "generated_entity"):
            if clean not in reused_gen_set:
                reused_gen_set.append(clean)

    for idx, sc in enumerate(scenes):
        if directives and idx < len(directives) and isinstance(directives[idx], dict):
            meta = directives[idx]
        elif isinstance(getattr(sc, "shot_config", None), dict):
            meta = sc.shot_config
        else:
            meta = {
                "required_props": getattr(sc, "required_props", []) or [],
                "focus_prop": getattr(sc, "focus_prop", ""),
                "characters": getattr(sc, "characters", []) or [],
            }
        for p_id in list(meta.get("required_props") or []):
            _track_existing(str(p_id))
        if meta.get("focus_prop"):
            _track_existing(str(meta["focus_prop"]))
        for ch in meta.get("characters") or []:
            if isinstance(ch, dict) and ch.get("type"):
                _track_existing(str(ch["type"]))

    missing_specs = find_missing_assets_for_scenes(scenes, directives=directives, registry=reg)

    for spec in missing_specs:
        GENERATED_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        out_path = GENERATED_ASSETS_DIR / f"{spec.asset_id}.py"
        code = ""
        source_mode = "procedural"
        ok = False
        stats: dict[str, int] = {}
        err_msg = ""

        if GEMINI_API_KEY:
            try:
                code = _generate_code_with_gemini(spec)
                source_mode = "llm"
                ok, stats, err_msg = validate_generated_asset_code(code, spec.asset_id)
                if not ok:
                    code_retry = _generate_code_with_gemini(
                        spec,
                        previous_error=err_msg,
                        previous_code=code,
                    )
                    ok_r, stats_r, err_r = validate_generated_asset_code(code_retry, spec.asset_id)
                    if ok_r:
                        code = code_retry
                        ok, stats, err_msg = True, stats_r, ""
                        source_mode = "llm_retry"
                    else:
                        err_msg = err_r
            except Exception as exc:
                err_msg = str(exc)
                ok = False

        if not ok:
            proc_code = _generate_procedural_asset_code(spec)
            ok_p, stats_p, err_p = validate_generated_asset_code(proc_code, spec.asset_id)
            if ok_p:
                code = proc_code
                ok = True
                stats = stats_p
                err_msg = ""
                source_mode = "procedural"
            else:
                err_msg = err_p or err_msg

        if ok:
            out_path.write_text(code, encoding="utf-8")
            reg.register_generated_asset(
                asset_id=spec.asset_id,
                kind=spec.kind,
                module_path=out_path,
                description=spec.description,
                fallback_native=spec.fallback_native,
                biome_tags=spec.biome_tags,
                source_mode=source_mode,
                vertex_count=stats.get("vertex_count", 0),
                parts_count=stats.get("parts_count", 1),
            )
            report.newly_synthesized.append(
                SynthesizedAssetInfo(
                    asset_id=spec.asset_id,
                    kind=spec.kind,
                    module_path=str(out_path),
                    source_mode=source_mode,
                    validation_ok=True,
                    vertex_count=stats.get("vertex_count", 0),
                    parts_count=stats.get("parts_count", 1),
                    fallback_native=spec.fallback_native,
                )
            )
            _inject_asset_into_scene_list(spec, scenes, directives)
        else:
            report.fallbacks_used.append(
                {
                    "asset_id": spec.asset_id,
                    "fallback_native": spec.fallback_native,
                    "error": err_msg[:300],
                }
            )

    report.reused_native = reused_native_set
    report.reused_generated = reused_gen_set
    return report


def synthesize_missing_assets(
    script: AdaptedScript,
    directives: list[dict] | None = None,
    registry: AssetRegistry | None = None,
) -> AssetSyncReport:
    """Wrapper para `AdaptedScript` delegando a `synthesize_missing_assets_for_scenes`."""
    return synthesize_missing_assets_for_scenes(script.scenes, directives=directives, registry=registry)


def _inject_asset_into_scene_list(
    spec: MissingAssetSpec,
    scenes: list[Any],
    directives: list[dict] | None,
) -> None:
    """Garante que as cenas relevantes (`SceneSpec` ou `LongSceneSpec`) incluam o ativo sintetizado."""
    for sc_idx in spec.scene_indices:
        if not (1 <= sc_idx <= len(scenes)):
            continue
        targets: list[dict] = []
        sc = scenes[sc_idx - 1]
        if hasattr(sc, "shot_config"):
            if not isinstance(sc.shot_config, dict):
                sc.shot_config = {}
            targets.append(sc.shot_config)
        if directives and sc_idx - 1 < len(directives) and isinstance(directives[sc_idx - 1], dict):
            if not targets or directives[sc_idx - 1] is not targets[0]:
                targets.append(directives[sc_idx - 1])

        for meta in targets:
            if spec.kind == "prop":
                req = list(meta.get("required_props") or [])
                if spec.asset_id not in req:
                    req.append(spec.asset_id)
                meta["required_props"] = req
                meta["focus_prop"] = spec.asset_id
                if not meta.get("prop_action"):
                    meta["prop_action"] = "vibrate_shake"
                if meta.get("camera_shot") in ("medium_character", "over_shoulder", ""):
                    meta["camera_shot"] = "action_focus"
                    meta["camera_mode"] = "action_focus"
            else:
                chars = list(meta.get("characters") or [])
                replaced = False
                for c in chars:
                    if isinstance(c, dict) and c.get("role") != "protagonist" and c.get("type") not in (
                        "protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard", "partner_or_friend", "child_or_elderly"
                    ):
                        c["type"] = spec.asset_id
                        replaced = True
                        break
                if not replaced:
                    chars.append({"type": spec.asset_id, "anim": "lurk_peek"})
                meta["characters"] = chars
                meta["entity"] = "none"
                if meta.get("camera_shot") not in ("creature_detail", "entity_reveal"):
                    meta["camera_shot"] = "creature_detail"
                    meta["camera_mode"] = "creature_detail"

        # Sincroniza atributos planos se for `LongSceneSpec`
        if not hasattr(sc, "shot_config") and directives and sc_idx - 1 < len(directives):
            m = directives[sc_idx - 1]
            sc.required_props = list(m.get("required_props") or [])
            sc.focus_prop = str(m.get("focus_prop", ""))
            sc.prop_action = str(m.get("prop_action", ""))
            sc.camera_shot = str(m.get("camera_shot", sc.camera_shot))
            sc.camera_mode = str(m.get("camera_mode", sc.camera_mode))
            sc.characters = list(m.get("characters") or [])
            sc.entity = str(m.get("entity", sc.entity))
