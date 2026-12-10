"""Registro unificado e auto-expansível de props e entidades 3D (`AssetRegistry`).

Unifica a busca e instanciação:
1. Primeiro verifica nos catálogos nativos (`src/prop_factory_3d.py` e `src/entity_factory_3d.py`).
2. Se não existir no catálogo nativo, busca em `src/generated_assets/` via `registry.json`.
3. Caso ainda não exista ou falhe ao carregar, utiliza o ativo nativo de fallback sem quebrar o renderizador.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import numpy as np

from src.entity_factory_3d import ALL_ENTITY_TYPES, EntityFactory3D
from src.lowpoly3d_rigs import CharacterRig3D, RigPart
from src.prop_factory_3d import PROP_NAMES, ProceduralProp3D, PropFactory3D

GENERATED_ASSETS_DIR = Path(__file__).resolve().parent / "generated_assets"
REGISTRY_FILE = GENERATED_ASSETS_DIR / "registry.json"

NATIVE_PROP_SET: frozenset[str] = frozenset(PROP_NAMES)
NATIVE_ENTITY_SET: frozenset[str] = frozenset(ALL_ENTITY_TYPES)

# Aliases curtos usados pelo diretor de cena -> nomes reais no PropFactory3D
PROP_DIRECTOR_ALIASES: dict[str, str] = {
    "tv": "crt_tv",
    "monitor": "security_monitors",
    "phone": "landline_phone",
    "door": "door_with_handle",
    "door_handle": "door_with_handle",
    "handle": "door_with_handle",
    "window": "window_with_glass",
    "mirror": "wall_mirror",
    "chair": "rocking_chair",
    "car": "sedan_car",
    "headlights": "sedan_car",
    "tent": "camping_tent",
    "tree": "pine_tree",
    "sofa": "sofa_couch",
    "bed": "bed_with_blanket",
    "counter": "kitchen_counter",
    "boxes": "cardboard_box_stack",
    "cup": "glass_or_mug",
    "bulb": "ceiling_pull_bulb",
    "lamp": "table_lamp",
    "fence": "wooden_fence",
    "sink": "kitchen_counter",
    "desk": "security_monitors",
}


def _ensure_generated_dir() -> None:
    GENERATED_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    init_file = GENERATED_ASSETS_DIR / "__init__.py"
    if not init_file.exists():
        init_file.write_text(
            '"""Pacote de ativos 3D sintetizados sob demanda."""\n',
            encoding="utf-8",
        )
    if not REGISTRY_FILE.exists():
        REGISTRY_FILE.write_text(
            json.dumps({"version": 1, "assets": {}}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class AssetRegistry:
    """Catálogo auto-expansível que unifica fábricas nativas e módulos gerados em `src/generated_assets/`."""

    def __init__(self, registry_file: Path | None = None) -> None:
        _ensure_generated_dir()
        self.registry_file = registry_file or REGISTRY_FILE
        self._module_cache: dict[str, Any] = {}

    def load_registry(self) -> dict[str, Any]:
        _ensure_generated_dir()
        try:
            data = json.loads(self.registry_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("assets"), dict):
                return data
        except Exception:
            pass
        return {"version": 1, "assets": {}}

    def save_registry(self, data: dict[str, Any]) -> None:
        _ensure_generated_dir()
        self.registry_file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def normalize_prop_id(self, prop_id: str) -> str:
        clean = (prop_id or "").strip()
        return PROP_DIRECTOR_ALIASES.get(clean, clean)

    def resolve_source(self, asset_id: str) -> str:
        """Retorna a origem do ativo: native_prop | native_entity | generated_prop | generated_entity | missing."""
        clean = (asset_id or "").strip()
        if not clean:
            return "missing"
        norm_prop = self.normalize_prop_id(clean)
        if norm_prop in NATIVE_PROP_SET:
            return "native_prop"
        if clean in NATIVE_ENTITY_SET:
            return "native_entity"
        reg = self.load_registry()
        entry = reg.get("assets", {}).get(clean)
        if isinstance(entry, dict):
            mod_path = Path(entry.get("module_path", ""))
            if not mod_path.is_absolute():
                mod_path = GENERATED_ASSETS_DIR / mod_path.name
            if mod_path.exists():
                kind = str(entry.get("kind", "prop")).lower()
                return "generated_entity" if kind == "entity" else "generated_prop"
        return "missing"

    def has_asset(self, asset_id: str, kind: str | None = None) -> bool:
        src = self.resolve_source(asset_id)
        if src == "missing":
            return False
        if kind == "prop":
            return src in ("native_prop", "generated_prop")
        if kind == "entity":
            return src in ("native_entity", "generated_entity")
        return True

    def list_generated_assets(self, kind: str | None = None) -> dict[str, dict[str, Any]]:
        assets = dict(self.load_registry().get("assets", {}))
        if kind is None:
            return assets
        return {k: v for k, v in assets.items() if isinstance(v, dict) and v.get("kind") == kind}

    def register_generated_asset(
        self,
        asset_id: str,
        kind: str,
        module_path: str | Path,
        description: str,
        fallback_native: str,
        biome_tags: list[str] | None = None,
        source_mode: str = "procedural",
        vertex_count: int = 0,
        parts_count: int = 1,
    ) -> dict[str, Any]:
        reg = self.load_registry()
        p = Path(module_path)
        rel_name = p.name
        entry = {
            "asset_id": asset_id,
            "kind": "entity" if kind == "entity" else "prop",
            "module_path": rel_name,
            "description": description,
            "fallback_native": fallback_native,
            "biome_tags": list(biome_tags or []),
            "source_mode": source_mode,
            "vertex_count": int(vertex_count),
            "parts_count": int(parts_count),
        }
        reg.setdefault("assets", {})[asset_id] = entry
        self.save_registry(reg)
        self._module_cache.pop(asset_id, None)
        return entry

    def load_generated_module(self, asset_id: str) -> Any:
        if asset_id in self._module_cache:
            return self._module_cache[asset_id]
        reg = self.load_registry()
        entry = reg.get("assets", {}).get(asset_id)
        if not isinstance(entry, dict):
            raise KeyError(f"Ativo gerado '{asset_id}' não encontrado em registry.json.")
        mod_file = Path(entry.get("module_path", f"{asset_id}.py"))
        if not mod_file.is_absolute():
            mod_file = GENERATED_ASSETS_DIR / mod_file.name
        if not mod_file.exists():
            raise FileNotFoundError(f"Módulo do ativo gerado não encontrado: {mod_file}")
        spec = importlib.util.spec_from_file_location(f"src.generated_assets.{asset_id}", str(mod_file))
        if spec is None or spec.loader is None:
            raise ImportError(f"Não foi possível carregar spec para {mod_file}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self._module_cache[asset_id] = mod
        return mod

    def instantiate_generated(self, asset_id: str, scale: float = 1.0, seed: int = 0) -> Any:
        mod = self.load_generated_module(asset_id)
        cls = getattr(mod, "GeneratedAsset", None)
        if cls is None:
            raise AttributeError(f"Módulo '{asset_id}' não define classe 'GeneratedAsset'.")
        return cls(scale=scale, seed=seed)

    def create_prop(
        self,
        prop_type: str,
        pivot: tuple[float, float, float] | np.ndarray = (0.0, 0.0, 0.0),
        yaw: float = 0.0,
        scale: float = 1.0,
        action: str = "idle_subtle",
        seed: int = 0,
    ) -> ProceduralProp3D:
        norm_id = self.normalize_prop_id(prop_type)
        if norm_id in NATIVE_PROP_SET:
            return PropFactory3D.create(norm_id, pivot=pivot, yaw=yaw, scale=scale, action=action, seed=seed)

        src = self.resolve_source(prop_type)
        if src == "generated_prop":
            try:
                dyn = self.instantiate_generated(prop_type, scale=scale, seed=seed)
                part_arrays = [
                    np.asarray(p_data["verts"], dtype=np.float32)
                    for p_data in dyn.parts.values()
                    if isinstance(p_data, dict) and p_data.get("verts") is not None and len(p_data["verts"]) > 0
                ]
                combined = np.vstack(part_arrays) if part_arrays else np.zeros((0, 10), dtype=np.float32)
                piv_arr = np.array([float(pivot[0]), float(pivot[1]), float(pivot[2])], dtype=np.float32)
                is_em = bool(getattr(dyn, "is_emissive", False)) or any(
                    bool(p.get("is_emissive", False)) for p in dyn.parts.values() if isinstance(p, dict)
                )
                l_col = tuple(float(c) for c in getattr(dyn, "light_color", (1.0, 0.85, 0.65)))
                return ProceduralProp3D(
                    prop_type=prop_type,
                    verts=combined,
                    pivot=piv_arr,
                    action=action,
                    yaw=yaw,
                    scale=scale,
                    is_emissive=is_em,
                    base_emissive=1.0,
                    light_color=(l_col[0], l_col[1], l_col[2]),
                    dynamic_rig=dyn,
                )
            except Exception as exc:
                print(f"[Aviso] Falha ao instanciar prop gerado '{prop_type}' ({exc}); usando fallback.")

        reg_entry = self.load_registry().get("assets", {}).get(prop_type, {})
        fb = self.normalize_prop_id(str(reg_entry.get("fallback_native", "cardboard_box_stack")))
        if fb not in NATIVE_PROP_SET:
            fb = "cardboard_box_stack"
        return PropFactory3D.create(fb, pivot=pivot, yaw=yaw, scale=scale, action=action, seed=seed)

    def create_entity(
        self,
        entity_type: str,
        seed: int = 1998,
        outfit: str = "casual_home",
        has_backpack: bool | None = None,
        has_flashlight: bool | None = None,
        hair_style: str = "short",
        has_antlers: bool = False,
        coat_color: tuple[float, float, float] | None = None,
    ) -> CharacterRig3D:
        if entity_type in NATIVE_ENTITY_SET:
            return EntityFactory3D.create(
                entity_type=entity_type,
                seed=seed,
                outfit=outfit,
                has_backpack=has_backpack,
                has_flashlight=has_flashlight,
                hair_style=hair_style,
                has_antlers=has_antlers,
                coat_color=coat_color,
            )

        src = self.resolve_source(entity_type)
        if src == "generated_entity":
            try:
                dyn = self.instantiate_generated(entity_type, scale=1.0, seed=seed)
                rig_parts: list[RigPart] = []
                for p_name, p_data in dyn.parts.items():
                    if not isinstance(p_data, dict):
                        continue
                    verts = np.asarray(p_data.get("verts", np.zeros((0, 10), dtype=np.float32)), dtype=np.float32)
                    piv = tuple(float(v) for v in p_data.get("pivot", (0.0, 0.0, 0.0)))
                    parent = p_data.get("parent")
                    is_eye = bool(p_data.get("is_eye", False))
                    is_lamp = bool(p_data.get("is_emissive", False)) and not is_eye
                    rig_parts.append(
                        RigPart(
                            name=str(p_name),
                            parent=str(parent) if parent else None,
                            pivot_offset=(piv[0], piv[1], piv[2]),
                            verts=verts,
                            is_eye=is_eye,
                            is_lamp=is_lamp,
                        )
                    )
                if rig_parts:
                    return CharacterRig3D(
                        char_type=entity_type,
                        parts=rig_parts,
                        has_backpack=False,
                        has_flashlight=False,
                        dynamic_rig=dyn,
                    )
            except Exception as exc:
                print(f"[Aviso] Falha ao instanciar entidade gerada '{entity_type}' ({exc}); usando fallback.")

        reg_entry = self.load_registry().get("assets", {}).get(entity_type, {})
        fb = str(reg_entry.get("fallback_native", "shadow_person"))
        if fb not in NATIVE_ENTITY_SET:
            fb = "shadow_person"
        return EntityFactory3D.create(
            entity_type=fb,
            seed=seed,
            outfit=outfit,
            has_backpack=has_backpack,
            has_flashlight=has_flashlight,
            hair_style=hair_style,
            has_antlers=has_antlers,
            coat_color=coat_color,
        )
