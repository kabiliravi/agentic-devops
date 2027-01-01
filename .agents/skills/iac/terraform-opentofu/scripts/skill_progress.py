# SPDX-License-Identifier: GPL-3.0-only
"""Short-lived terminal feedback for blocking work. Never capture operation arguments."""
from contextlib import contextmanager
import os
import shutil
import sys
import threading

_active = threading.Lock()


def _interactive():
    """OpenSSH owns the prompt line. Never animate over hidden input."""
    try:
        if os.name == 'nt':
            import ctypes
            import msvcrt
            kernel = ctypes.windll.kernel32
            mode = ctypes.c_ulong()
            def flags(stream):
                handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
                return mode.value if kernel.GetConsoleMode(handle,ctypes.byref(mode)) else 0
            return bool(flags(sys.stdout) & 4 and flags(sys.stdin) & 4)
        import termios
        return bool(termios.tcgetattr(sys.stdin.fileno())[3] & termios.ECHO)
    except (OSError,ValueError,ImportError,AttributeError):
        return False


@contextmanager
def busy(label, *, prompt=False):
    """Show delayed progress until the caller hands control back to the terminal."""
    out = sys.stdout
    if (not out or not sys.stdin or not out.isatty() or not sys.stdin.isatty() or os.getenv('TERM')=='dumb'
            or os.getenv('SKILL_NO_SPINNER')=='1' or not _active.acquire(False)):
        yield
        return
    try:
        width = shutil.get_terminal_size().columns
        text = label[:max(1,width-14)]
        stop = threading.Event()
        drawn = threading.Event()
        def write(value):
            try:
                out.write(value)
                out.flush()
            except (ValueError,OSError):
                stop.set()
        if prompt:
            write('\r  '+text+'...\n')
        def animate():
            frame = 0
            if stop.wait(.25):
                return
            while not stop.is_set():
                glyph = '|/-\\'[frame%4]
                if prompt:
                    if not _interactive():
                        drawn.clear()
                        return
                    # A single write preserves the native prompt's cursor position.
                    write('\0337\033[1A\r'+glyph+'\0338')
                else:
                    write('\r'+glyph+' '+text+'... '+str(frame//8)+'s')
                drawn.set()
                frame += 1
                stop.wait(.125)
        worker = threading.Thread(target=animate,daemon=True,name='skill-progress')
        def finish():
            stop.set()
            worker.join()
            if drawn.is_set():
                if not prompt:
                    write('\r'+' '*(len(text)+12)+'\r')
                elif _interactive():
                    write('\0337\033[1A\r \0338')
                drawn.clear()
        worker.start()
        try:
            yield
        finally:
            finish()
    finally:
        _active.release()
