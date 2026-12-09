"""Graph package.

`build_graph` is exported lazily: agents import `graph.state`, which executes
this module, and eagerly importing `.build` here (which imports `agents`) would
close an import cycle. PEP 562 __getattr__ defers it until first use.
"""
from .state import PrizeState

__all__ = ["build_graph", "PrizeState"]


def __getattr__(name: str):
    if name == "build_graph":
        from .build import build_graph
        return build_graph
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
