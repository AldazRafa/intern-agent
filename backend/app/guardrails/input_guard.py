"""input_guard.

Reject prompt injection and attempts to override or reveal the system prompt
before a student message reaches the Prompt Composer.
"""


def screen_user_input(text: str) -> str:
    """TODO: return safe text or raise when the message tries to hijack the prompt."""
    raise NotImplementedError
