"""Reads what `strace -f` recorded about files."""

import re
from collections.abc import Iterator

CALLS = "openat,open,creat,mkdir,mkdirat,rename,renameat,renameat2,link,linkat,symlink,symlinkat,truncate"


def whole_lines(trace: str) -> Iterator[str]:
    """A call is written in two pieces when another thread speaks in the middle: the outcome is in the second."""
    begun: dict[str, str] = {}
    for line in trace.splitlines():
        process = line.partition(" ")[0]
        if line.endswith("<unfinished ...>"):
            begun[process] = line.removesuffix("<unfinished ...>")
        elif match := re.match(r"\d+ +<\.\.\. \w+ resumed>(.*)", line):
            yield begun.pop(process, "") + match[1]
        else:
            yield line
    yield from begun.values()


def written(trace: str) -> set[str]:
    """Every path that some process managed to open for writing, create or rename."""
    paths = set()
    for line in whole_lines(trace):
        call = re.sub(r'"[^"]*"|<[^>]*>', "", line)  # names must not be taken for flags
        if re.search(r"O_WRONLY|O_RDWR|O_CREAT|creat\(|mkdir|rename|link|truncate", call) and not re.search(r"= -1 ", call):
            paths |= {path for path in re.findall(r'"([^"]+)"', line) if not path.startswith(("/dev/", "/proc/"))}
    return paths
