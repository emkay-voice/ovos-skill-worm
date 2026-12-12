"""The game: crawling, steering, apples, crashes, lives - in every language."""
import json

import pytest

from conftest import LANGS, ROOT, load, words_for
from ovos_skill_worm import engine
from ovos_skill_worm.picture import compose


def game(words, seed=1, portrait=False):
    return engine.Game(engine.new_game(seed, portrait=portrait), words)


def steer(gm):
    """A player who heads for the apple, and doesn't crawl into the fence or itself if it can help it."""
    g = gm.g
    hx, hy = g["worm"][0]
    ax, ay = g["apple"]
    body = {tuple(p) for p in g["worm"][:-1]}

    def safe(way):
        dx, dy = engine.DIRS[way]
        x, y = hx + dx, hy + dy
        return 0 <= x < g["w"] and 0 <= y < g["h"] and (x, y) not in body and way != engine.BACK[g["dir"]]
    wanted = [w for w, ok in (("right", ax > hx), ("left", ax < hx), ("down", ay > hy), ("up", ay < hy)) if ok]
    for way in wanted + [g["dir"], "up", "down", "left", "right"]:
        if safe(way):
            return way
    return g["dir"]


def test_a_new_game(words):
    g = game(words).g
    assert len(g["worm"]) == 3 and g["dir"] == "right" and g["lives"] == 3 and g["points"] == 0
    assert (g["w"], g["h"]) == (20, 12) and g["apple"] not in g["worm"]
    p = game(words, portrait=True).g
    assert (p["w"], p["h"]) == (12, 20)


def test_ways_are_heard_in_order(words):
    gm = game(words)
    assert gm.ways_in("up") == ["up"]
    assert gm.ways_in("go left") == ["left"]
    assert gm.ways_in("up and then left") == ["up", "left"]
    assert gm.ways_in("banana") == []


def test_no_turning_straight_back(words):
    gm = game(words)
    gm.queue(["left"])                         # the worm crawls right: left would be into itself
    assert gm.g["queue"] == []
    gm.queue(["up", "left", "down", "right"])
    assert gm.g["queue"] == ["up", "left", "down"]


def test_crawling_and_eating(words):
    gm = game(words)
    g = gm.g
    hx, hy = g["worm"][0]
    g["apple"] = [hx + 1, hy]
    events = gm.step()
    assert ("apple", None) in events and len(g["worm"]) == 4 and g["points"] == 10 and g["apples"] == 1
    assert g["apple"] != [hx + 1, hy] and g["apple"] not in g["worm"]
    events = gm.step()
    assert events == [] and len(g["worm"]) == 4


def test_every_fifth_apple_is_quicker(words):
    gm = game(words)
    g = gm.g
    g["apples"] = 4
    g["apple"] = [g["worm"][0][0] + 1, g["worm"][0][1]]
    assert ("quicker", 1) in gm.step() and gm.quicker() == 1


def test_the_fence_costs_a_life(words):
    gm = game(words)
    events = []
    for _ in range(30):
        gm.g["apple"] = [0, 0]                 # out of the way
        events = gm.step()
        if events and events[0][0] == "crash":
            break
    assert events == [("crash", 2)] and gm.g["lives"] == 2
    assert len(gm.g["worm"]) == 3 and gm.g["dir"] == "right"    # back in the middle


def test_crawling_into_yourself(words):
    gm = game(words)
    g = gm.g
    g["worm"] = [[5, 5], [6, 5], [6, 6], [5, 6], [4, 6]]       # head at 5,5 going down into its body
    g["dir"] = "down"
    g["apple"] = [0, 0]
    assert gm.step()[0] == ("crash", 2)


def test_the_last_life(words):
    gm = game(words)
    gm.g["lives"] = 1
    gm.g["worm"][0] = [gm.g["w"] - 1, gm.g["worm"][0][1]]
    assert gm.step() == [("crash", 0), ("lost", None)] and gm.g["lost"]
    assert gm.step() == []


def test_a_golden_apple_now_and_then(words):
    gm = game(words)
    g = gm.g
    g["apples"] = engine.GOLD_EVERY - 1
    g["apple"] = [g["worm"][0][0] + 1, g["worm"][0][1]]
    events = gm.step()
    assert ("gold", None) in events and g["gold"]["left"] == engine.GOLD_TICKS - 1
    for _ in range(engine.GOLD_TICKS):
        g["gold"]["pos"] = [0, 0]
        if ("gold_gone", None) in gm.step():
            break
        g["worm"] = [[5, 5], [4, 5], [3, 5]]
        g["dir"] = "right"
    assert g["gold"] is None


def test_where_is_the_apple(words):
    gm = game(words)
    g = gm.g
    g["worm"][0] = [5, 5]
    g["apple"] = [8, 3]
    assert gm.where_apple() == "3 right and 2 up"


@pytest.mark.parametrize("lang", LANGS)
def test_a_game_can_be_played_in_every_language(lang):
    """A player who only says the language's own way words eats apples and gets points."""
    words = words_for(lang)
    gm = engine.Game(engine.new_game(3), words)
    for _ in range(400):
        if gm.g["lost"]:
            break
        line = words["ways"][steer(gm)][0]
        gm.queue(gm.ways_in(line))
        gm.step()
    assert gm.g["apples"] >= 15


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_has_every_text(lang):
    en, w = load(ROOT / "locale" / "en-US" / "worm.json"), load(ROOT / "locale" / lang / "worm.json")
    assert set(w) == set(en) and set(w["say"]) == set(en["say"]) and set(w["ways"]) == set(en["ways"])
    for key, text in en["say"].items():
        for slot in ("{where}", "{n}", "{way}", "{lives}", "{points}", "{apples}", "{best}", "{length}"):
            assert (slot in text) == (slot in w["say"][key]), (lang, key, slot)
    gm = engine.Game(engine.new_game(1), words_for(lang))
    for way, names in w["ways"].items():
        for name in names:
            assert gm.ways_in(name) == [way], (lang, name)


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_has_its_play_sentences(lang):
    rows = (ROOT / "test" / "end2end" / f"golden_utterances_{lang}.jsonl").read_text(encoding="utf-8").splitlines()
    intent = (ROOT / "locale" / lang / "play.intent").read_text(encoding="utf-8").split("\n")
    assert {json.loads(r)["utterance"] for r in rows} == {line for line in intent if line}


def test_a_game_is_plain_json(words):
    gm = game(words)
    gm.step()
    again = engine.Game(json.loads(json.dumps(gm.g)), words)
    assert again.g["worm"] == gm.g["worm"]


@pytest.mark.parametrize("portrait", [False, True])
def test_the_picture(words, portrait):
    gm = game(words, portrait=portrait)
    gm.g["gold"] = {"pos": [0, 0], "left": 5}
    svg = compose(gm.g, words, "The Worm", overlay="PAUSE", best=90, portrait=portrait)
    assert svg.startswith("<svg") and ('viewBox="0 0 480 960"' in svg) == portrait
    assert "THE WORM" in svg and "PAUSE" in svg and ">90<" in svg and 'url(#gold)' in svg
