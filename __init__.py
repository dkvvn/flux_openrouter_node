"""Top-level package for flux_openrouter_node."""

__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
    "WEB_DIRECTORY",
]

__author__ = """Danila Vyacheslavovich"""
__email__ = "109230884+dkvvn@users.noreply.github.com"
__version__ = "0.5.0"

from .src.flux_openrouter_node.nodes import NODE_CLASS_MAPPINGS  # type: ignore[import-not-found]
from .src.flux_openrouter_node.nodes import NODE_DISPLAY_NAME_MAPPINGS

WEB_DIRECTORY = "./web"
