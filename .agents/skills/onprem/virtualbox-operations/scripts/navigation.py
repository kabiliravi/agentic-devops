"""Menu navigation only. Never interpret credentials or approvals as menu keys."""
from console_ui import ask, say

# The Debian helpers run in child processes. These two exits signal navigation.
PARENT = 90
MAIN = 91


class Jump(SystemExit):
    """Unwind an unsubmitted menu without recording a successful operation."""


def location(*trail):
    say(" > ".join(("Main", *trail)), kind="title")


def read(label, parent="parent menu", *, lowercase_b=False):
    say("B Back to " + parent, icon="🔙")
    say("M Main menu", icon="🏠")
    say("@ AI help / customize")
    reply = ask(label).strip()
    while reply == "@":
        from skill_ai import help_session
        help_session("virtualbox-operations")
        reply = ask(label).strip()
    if reply == "B" or (not lowercase_b and reply == "b"):
        raise Jump(PARENT)
    if reply.lower() == "m":
        raise Jump(MAIN)
    return reply
