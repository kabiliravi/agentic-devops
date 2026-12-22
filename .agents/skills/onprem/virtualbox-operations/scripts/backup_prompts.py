"""Interactive editing and explicit choices for the backup guide."""
import navigation as nav
from console_ui import enable_editing, say as print, ask as input


def confirm(prompt, token):
    while True:
        reply = input(prompt)
        if reply.upper() in ("B", "M") and reply != token:
            raise nav.Jump(nav.PARENT if reply.upper() == "B" else nav.MAIN)
        if reply == token:
            return True
        if not reply:
            return False
        print(f"Unrecognized input. Type {token} exactly or press Enter to decline.")


def number(prompt, count, navigation=False, default=""):
    if not count:
        raise ValueError("No choices available")
    while True:
        label = f"{prompt} (1-{count}) [{default}]: " if default else f"{prompt} (1-{count}, Enter cancels): "
        answer = nav.read(label) if navigation else input(label).strip()
        answer = answer or default
        if not answer:
            raise ValueError("Cancelled")
        if answer.isascii() and answer.isdecimal() and len(answer) <= 9 and 1 <= int(answer) <= count:
            return int(answer) - 1
        print("Enter the displayed number only.")


def choose(label, items, default=""):
    icons = {
        "KVM operation": ("👀", "✅", "🔎", "🔧", "↩️"),
        "Retirement action": ("📤", "📦", "🗑️", "♻️"),
        "Headless provisioning method": ("📋", "💿", "🤖"),
        "Clone using": ("🌐", "🔑"),
    }.get(label)
    for index, item in enumerate(items, 1):
        print(index, item, icon=icons[index - 1] if icons else "🔹")
    return number(label, len(items), navigation=True, default=default)
