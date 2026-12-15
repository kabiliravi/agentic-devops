"""Interactive editing and explicit choices for the backup guide."""
import sys
from console_ui import say as print, ask as input


def enable_editing():
    if not sys.stdin.isatty():
        return
    try:
        import readline
    except ImportError:
        return
    readline.set_auto_history(False)
    if "libedit" not in (readline.__doc__ or ""):
        for binding in (r'"\C-?": backward-delete-char', r'"\C-h": backward-delete-char',
                        r'"\e[3~": delete-char', r'"\e[D": backward-char',
                        r'"\e[C": forward-char', r'"\C-u": unix-line-discard'):
            readline.parse_and_bind(binding)


def confirm(prompt, token):
    while True:
        reply = input(prompt)
        if reply == token:
            return True
        if not reply:
            return False
        print(f"Unrecognized input. Type {token} exactly or press Enter to decline.")


def number(prompt, count):
    if not count:
        raise ValueError("No choices available")
    while True:
        answer = input(f"{prompt} (1-{count}, Enter cancels): ").strip()
        if not answer:
            raise ValueError("Cancelled")
        if answer.isascii() and answer.isdecimal() and len(answer) <= 9 and 1 <= int(answer) <= count:
            return int(answer) - 1
        print("Enter the displayed number only.")


def choose(label, items):
    icons = {
        "KVM operation": ("👀", "✅", "🔎", "🔧", "↩️"),
        "Retirement action": ("📤", "📦", "🗑️", "♻️"),
        "Headless provisioning method": ("📋", "💿", "🤖"),
        "Clone using": ("🌐", "🔑"),
    }.get(label)
    for index, item in enumerate(items, 1):
        print(index, item, icon=icons[index - 1] if icons else "🔹")
    return number(label, len(items))
