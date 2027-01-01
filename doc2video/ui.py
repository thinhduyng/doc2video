import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime

from pyfiglet import figlet_format
from rich.console import Console
from rich.live import Live
from rich.text import Text

GRADIENT = ["#d700ff", "#ff00d7", "#ff1493", "#ff5fd7", "#ff87ff"]
SPINNER = "|/-\\"


class UI:
    def __init__(self, plain: bool = False) -> None:
        self.plain = plain or not sys.stdout.isatty()
        self.console = Console(
            color_system=None if self.plain else "auto", highlight=False
        )

    def banner(self) -> None:
        if self.plain:
            return
        art = figlet_format("DOC2VIDEO", font="standard", width=200)
        rows = [row for row in art.splitlines() if row.strip()]
        self.console.print()
        for row, color in zip(rows, GRADIENT, strict=True):
            self.console.print(
                Text(f"  {row}", style=f"bold {color}"), no_wrap=True, overflow="crop"
            )
        self.console.print(
            Text.assemble(
                ("  --| ", "dim"), ("GROUNDED VIDEO FROM DOCUMENTS", "magenta")
            )
        )
        self.console.print()

    def start(self, message: str) -> None:
        self._print(_line("[*]", "START", "magenta", message))

    def done(self, path: str) -> None:
        message = _pair("PIPELINE COMPLETE", path, "green")
        self._print(_line("[*]", "DONE", "magenta", message))

    def info(self, label: str, key: str, value: object, style: str = "cyan") -> None:
        self._print(_line("[>]", label, "cyan", _pair(key, value, style)))

    def warn(self, label: str, key: str, value: object) -> None:
        self._print(_line("[!]", label, "yellow", _pair(key, value, "yellow")))

    def error(self, message: str) -> None:
        self._print(_line("[x]", "ERROR", "red", message))

    @contextmanager
    def progress(self, label: str, message: str) -> Generator[None]:
        """Animate a line while the body runs, then log it with the elapsed time."""
        started = time.monotonic()

        def frame() -> Text:
            elapsed = time.monotonic() - started
            spinner = SPINNER[int(elapsed * 10) % len(SPINNER)]
            body = Text.assemble(message, (f" {spinner} ", "cyan"), f"{elapsed:.1f}s")
            return _line("[~]", label, "magenta", body)

        if self.plain:
            yield
        else:
            with Live(
                get_renderable=frame,
                console=self.console,
                refresh_per_second=10,
                transient=True,
            ):
                yield
        elapsed = time.monotonic() - started
        self._print(_line("[~]", label, "magenta", f"{message} - {elapsed:.1f}s"))

    def _print(self, line: Text) -> None:
        self.console.print(line, soft_wrap=True)


def _pair(key: str, value: object, style: str) -> Text:
    return Text.assemble(key, (" :: ", "dim"), (str(value), style))


def _line(symbol: str, label: str, color: str, message: str | Text) -> Text:
    return Text.assemble(
        (f"{datetime.now():%H:%M:%S} ", "dim"),
        (f"{symbol} {label:<6} ", color),
        message,
    )
