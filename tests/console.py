"""Runs shell commands on a simulated terminal and answers their questions."""

import os
import pty
import re
import select
import time
from dataclasses import dataclass

ENVIRONMENT_QUESTION = re.compile(r"Continuare lo stesso\? \[s/N\] $")


@dataclass
class Result:
    code: int
    screen: str
    pending: list  # answers nobody asked for


def converse(script: str, answers: list, cwd, env: dict, accept_environment: bool = True, timeout: float = 90) -> Result:
    """`answers` are pairs (regular expression, reply), used in order.

    A reply can be a function of everything seen on the screen. Every question must
    be expected: an unexpected one stops the test with a timeout.
    """
    pid, terminal = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe("bash", ["bash", "-o", "pipefail", "-c", script], env)
    screen, seen, waiting, deadline = "", 0, list(answers), time.monotonic() + timeout
    in_environment = False
    while True:
        if time.monotonic() > deadline:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
            raise TimeoutError(f"waiting for {waiting[:1]} after:\n{screen[-1500:]}")
        if select.select([terminal], [], [], 0.2)[0]:
            try:
                screen += os.read(terminal, 65536).decode("utf-8", "replace")
            except OSError:  # every process closed the terminal
                break
        fresh = screen[seen:]
        in_environment = in_environment or "Controlli sull'ambiente" in fresh
        if in_environment and ENVIRONMENT_QUESTION.search(fresh):
            os.write(terminal, b"s\n" if accept_environment else b"n\n")
            seen, in_environment = len(screen), False
        elif waiting and re.search(waiting[0][0], fresh):
            reply = waiting.pop(0)[1]
            os.write(terminal, (reply(screen) if callable(reply) else reply).encode())
            seen = len(screen)
    os.close(terminal)
    return Result(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), screen, waiting)


def shown_code(screen: str) -> str:
    """The code of the last alternate screen, without the spaces between its groups."""
    return "".join(re.search(r"([0-9a-z]{6}) {3}([0-9a-z]{6}) {3}([0-9a-z]{6})", screen[screen.rindex("\x1b[?1049h"):]).groups())


def shown_words(screen: str) -> str:
    """The numbered words of the last alternate screen, in order."""
    page = screen[screen.rindex("\x1b[?1049h"):]
    found = {int(number): word for number, word in re.findall(r"(\d+)\. ([a-z]+)", page)}
    return " ".join(found[number] for number in sorted(found))
