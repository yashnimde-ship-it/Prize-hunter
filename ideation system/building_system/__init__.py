"""Building system — everything that turns the chosen solution into real code.

Split out from `agents/` because this stage is about to grow a second
implementation: `builder.py` generates a scaffold in one LLM call, and the
planned Claude Code / Agent SDK builder will instead create the repo, run it,
read the errors and fix them. Both live here behind the same `build_node`
contract so the graph does not need to care which one is wired in.

Note the underscore: a directory named "building system" cannot be a Python
package — `import building system` is a syntax error — so the importable name
is `building_system`.
"""
from .builder import build_node, write_scaffold

__all__ = ["build_node", "write_scaffold"]
