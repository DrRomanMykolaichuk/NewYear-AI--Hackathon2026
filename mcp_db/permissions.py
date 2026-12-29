"""MCP authorization policy. Identity authentication belongs to agents."""
from types import MappingProxyType

PERMISSIONS = MappingProxyType({
    "create_run": frozenset({"head"}),
    "manual": frozenset({"head"}),
    "dialogue": frozenset({"head"}),
    "recommendation": frozenset({"education", "research"}),
    "decision": frozenset({"head"}),
})


def allowed(action, actor_role):
    """Deny unknown actions and roles; never infer identity from a run ID."""
    return (isinstance(action, str) and isinstance(actor_role, str)
            and actor_role in PERMISSIONS.get(action, frozenset()))
