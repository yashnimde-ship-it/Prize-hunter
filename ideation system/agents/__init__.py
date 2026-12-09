from .architect import architect_node
from .competitor import competitors_node
from .critic import critic_node
from .deep_dive import deep_dive_node
from .explainer import explain_node
from .innovator import ideate_node, innovation_node, rebut_node
from .judge import judge_node
from .researcher import research_node
from .supervisor import brief_node
from .synthesizer import synthesize_node
from .trend_scout import trends_node

__all__ = [
    "brief_node", "research_node", "trends_node", "competitors_node",
    "architect_node", "innovation_node", "deep_dive_node", "ideate_node",
    "critic_node", "rebut_node", "judge_node", "synthesize_node",
    "build_node", "write_scaffold", "explain_node",
]


def __getattr__(name: str):
    """Re-export the build stage lazily.

    `building_system.builder` imports `agents._common`, so importing it eagerly
    here would close a cycle (agents → building_system → agents). PEP 562 defers
    it until first use, which keeps `from agents import build_node` working for
    existing callers.
    """
    if name in ("build_node", "write_scaffold"):
        import building_system
        return getattr(building_system, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
