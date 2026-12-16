"""Pacote modular do Diretor Cinematográfico (2.5D e 3D Low-Poly) em ordem estritamente acíclica."""

from __future__ import annotations

from src.director.models import *  # noqa: F401, F403
from src.director.models import __all__ as _MODELS_ALL
from src.director.cast_and_rules import *  # noqa: F401, F403
from src.director.cast_and_rules import __all__ as _CAST_RULES_ALL
from src.director.planner_25d import *  # noqa: F401, F403
from src.director.planner_25d import __all__ as _PLANNER_25D_ALL
from src.director.planner_3d import *  # noqa: F401, F403
from src.director.planner_3d import __all__ as _PLANNER_3D_ALL
from src.director.renderer_25d import *  # noqa: F401, F403
from src.director.renderer_25d import __all__ as _RENDERER_25D_ALL

__all__ = [
    *_MODELS_ALL,
    *_CAST_RULES_ALL,
    *_PLANNER_25D_ALL,
    *_PLANNER_3D_ALL,
    *_RENDERER_25D_ALL,
]
