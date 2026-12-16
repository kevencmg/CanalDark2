"""Facade de compatibilidade para o Diretor Cinematográfico (`src.director`).

Mantém todos os imports históricos (`from src.story_director import ...` e `import src.story_director as sd`)
re-exportando os 5 submódulos acíclicos de `src.director` e os helpers de `src.flat25d_animator`.
"""

from __future__ import annotations

from src.director import *  # noqa: F401, F403
from src.director import __all__ as _DIRECTOR_ALL
from src.flat25d_animator import H, W, _rounded_rect  # noqa: F401

__all__ = [
    *_DIRECTOR_ALL,
    "W",
    "H",
    "_rounded_rect",
]
