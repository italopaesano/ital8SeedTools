"""Takes again the four pictures of the README, in English, from a real session on a virtual screen: docs/images.

Usage, inside `nix develop`: I8ST_SHOTS=FOLDER dev/recinto.sh xvfb-run -a -s '-screen 0 1100x820x24' python dev/schermate.py
Then copy the pictures from FOLDER to docs/images. The computer is a pretended one: a chip, and nothing in the way.
"""

import os
import sys
import time
from pathlib import Path

HOME = Path("/tmp/casa")
HOME.mkdir()
os.environ |= {"HOME": str(HOME), "LANGUAGE": "en"}
os.chdir(HOME)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

import gui_scenarios as scenes
from PIL import Image
from robot import Robot, on_screen, perform

from ital8_seed_tools.seed import sources
from ital8_seed_tools.system import envcheck

FOLDER = Path(os.environ["I8ST_SHOTS"])


def picture(r: Robot, name: str) -> None:
    time.sleep(1)
    r.point_at(1090, 810)  # out of the way
    time.sleep(0.5)
    r.shot(name)
    (taken,) = FOLDER.glob(f"*-{name}.png")
    image = Image.open(taken).convert("RGB")
    size = on_screen(lambda: (r.main.get_width(), r.main.get_height()))
    image = image.crop((5, 5, size[0] + 5, size[1] + 5))  # around it there is the room for a shadow
    image.quantize(256, dither=Image.Dither.NONE).save(FOLDER / f"{name}.png", optimize=True)
    taken.unlink()


def journey(r: Robot) -> None:
    r.wait("What would you like to do?")
    picture(r, "start")
    r.click("Generate a new seed")
    r.wait_text("never weaker")
    r.click("Skip")
    r.wait_text("The computer has drawn")
    r.click("Go to the chip")
    r.wait_text("Go to the keyboard")
    r.click("Go to the keyboard")
    time.sleep(1)
    r.type("kd93jfm2 xqpw0dkc7 ,mzlq9ue83 hfnaqz8 2jdkw0sx7 vbn4 plqk28 sjw93 m")
    r.click("Next")
    r.wait("The map of the keys")
    time.sleep(1.5)
    picture(r, "sea")
    r.click("Straight to the chest")
    r.wait("The crossroads")
    r.click("I hide it")
    r.wait("Plan the hideout")
    r.click("Down we go")
    r.wait("The hideout")
    r.click("Go down to the crypt")
    r.wait("What closes the crypt?")
    r.click("8 words")
    r.wait("The password of the crypt")
    r.click("Uncover")
    r.click("Close the crypt")
    r.wait("The hideout")
    r.click("Go to the wall")
    r.wait("Choose the image")
    r.click("copertura.png")
    r.click("Next")
    scenes.new_password(r, "Password of the wall", "hidden")
    r.wait("The hideout")
    r.click("Go to the hatch")
    r.wait("What kind of hatch?")
    r.click("Next")
    scenes.new_password(r, "Password of the hatch", "weaker")
    r.wait("The hideout")
    time.sleep(2)
    picture(r, "hideout")
    r.click("Get out with the file")
    r.wait("Where do I save the file?")
    r.click("Save")
    while r.title() != "The hideout":
        if r.title() == "Are you sure?":
            r.click("Save here anyway")
        time.sleep(0.1)
    r.click("Draw the map")
    r.wait("What may the map say?")
    r.click("Next")
    r.wait("Your treasure map")
    picture(r, "map")


if __name__ == "__main__":
    scenes.prepare(in_a_hurry=True)
    scenes.protection.STRENGTHS.pop(0)  # the light parameters of the tests
    envcheck.run = lambda *_: []
    sources.detect = lambda: sources.TPM
    sources._READERS[sources.TPM] = lambda: os.urandom(32)
    perform(journey, FOLDER)
