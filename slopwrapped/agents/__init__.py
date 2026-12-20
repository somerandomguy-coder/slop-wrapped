"""One module per agent. Each has NAME and collect(ctx, home) -> (sessions, notes).

To add an agent: copy the closest module, yield model.Session objects, and list it in ALL.
Open everything read-only, and only count what the person typed as prompts.
"""
from . import antigravity, claude, codex, cursor, grok

ALL = [claude, codex, antigravity, cursor, grok]
