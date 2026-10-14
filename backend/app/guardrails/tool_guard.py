"""tool_guard.

Allow only known MCP tools. GitHub tools stay read-only. Reject tool
arguments that try to smuggle a new instruction or a write action.
"""


def authorize_tool_call(tool_name: str, arguments: dict[str, str]) -> None:
    """TODO: allow the call or raise. Do not execute the tool here."""
    raise NotImplementedError
