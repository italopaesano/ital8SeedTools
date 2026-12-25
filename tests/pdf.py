"""Reads a PDF back with poppler: what is written on each page, and where."""

import re
import subprocess
from dataclasses import dataclass
from html import unescape


@dataclass
class Page:
    width: float
    height: float
    words: list[tuple[str, float, float, float, float]]  # and left, top, right, bottom

    @property
    def text(self) -> str:
        return " ".join(word for word, *_ in self.words)


def read_pdf(data: bytes) -> list[Page]:
    found = subprocess.run(["pdftotext", "-bbox", "-", "-"], input=data, capture_output=True, check=True).stdout.decode()
    pages = []
    for page in re.findall(r"<page .*?</page>", found, re.DOTALL):
        width, height = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', page).groups()
        words = [(unescape(word), *map(float, box)) for *box, word in re.findall(
            r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>', page)]
        pages.append(Page(float(width), float(height), words))
    return pages
