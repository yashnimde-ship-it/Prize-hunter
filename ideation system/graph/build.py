"""LangGraph wiring.

    brief
      ├── research ─┐
      ├── trends   ─┤
      ├── competitors ─┤ (parallel fan-out, results merge via additive reducer)
      ├── architect ─┤
      └── innovation ─┘
                     └── ideate ── critic ⇄ rebut ── judge ── synthesize

The critic/rebut loop exits only when the CRITIC rules the fatal flaw
structurally fixed, or the round budget runs out — the agent that wrote the fix
does not get to grade it.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from agents import (architect_node, brief_node, build_node, competitors_node,
                    critic_node, deep_dive_node, explain_node, ideate_node,
                    innovation_node, judge_node, rebut_node, research_node,
                    synthesize_node, trends_node)
from graph.state import PrizeState

RESEARCHERS = {
    "research": research_node,
    "trends": trends_node,
    "competitors": competitors_node,
    "architect": architect_node,
    "innovation": innovation_node,
}


def _after_critic(state: PrizeState) -> str:
    """The critic has just ruled on the previous rebuttal.

    Only the critic can end the debate early, and only by declaring the fatal
    flaw structurally fixed. Round 0 always proceeds to a rebuttal because there
    is nothing to adjudicate yet.
    """
    if state.get("round", 0) > 0 and state.get("flaw_resolved", False):
        return "judge"
    return "rebut"


def _wants_concise(state: PrizeState) -> str:
    return "explain" if state.get("concise") else "end"


def _after_rebut(state: PrizeState) -> str:
    """Back to the critic while the round budget lasts; otherwise stop."""
    return "critic" if state.get("round", 0) < state.get("max_rounds", 2) else "judge"


def build_graph(checkpointer=None):
    g = StateGraph(PrizeState)

    g.add_node("brief", brief_node)
    for name, fn in RESEARCHERS.items():
        g.add_node(name, fn)
    g.add_node("deep_dive", deep_dive_node)
    g.add_node("ideate", ideate_node)
    g.add_node("critic", critic_node)
    g.add_node("rebut", rebut_node)
    g.add_node("judge", judge_node)
    g.add_node("synthesize", synthesize_node)
    g.add_node("build", build_node)
    g.add_node("explain", explain_node)

    g.add_edge(START, "brief")
    for name in RESEARCHERS:            # fan out
        g.add_edge("brief", name)
        g.add_edge(name, "deep_dive")   # fan in — deep_dive waits for all five

    g.add_edge("deep_dive", "ideate")
    g.add_edge("ideate", "critic")
    g.add_conditional_edges("critic", _after_critic,
                            {"rebut": "rebut", "judge": "judge"})
    g.add_conditional_edges("rebut", _after_rebut,
                            {"critic": "critic", "judge": "judge"})
    g.add_edge("judge", "synthesize")
    g.add_edge("synthesize", "build")   # scaffold follows the finished plan
    # The plain-language rewrite is opt-in (/concise) so a default run does not
    # pay for a call it will not use.
    g.add_conditional_edges("build", _wants_concise,
                            {"explain": "explain", "end": END})
    g.add_edge("explain", END)

    return g.compile(checkpointer=checkpointer)
