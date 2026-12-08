import sys


def configure_console_encoding():

    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def log(message):

    try:
        print(message)
    except UnicodeEncodeError:
        print(str(message).replace("\u20b9", "Rs."))
