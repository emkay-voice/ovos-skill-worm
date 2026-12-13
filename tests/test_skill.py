"""The skill on a fake bus: starting, steering by voice, the clock, lives, the record, OCP, the panel."""
import json

from ovos_bus_client.message import Message

from conftest import ROOT, sent


def say(text):
    return Message("test", {"utterance": text, "lang": "en-US"})


def heard(skill, text):
    return skill.converse(Message("test", {"utterances": [text], "lang": "en-US"}))


def test_play(skill):
    skill.handle_play(say("play the worm"))
    assert skill.game and skill.said[-1].startswith("Welcome to The Worm!")
    assert skill.pages == ["SYSTEM_ImageFrame"] and skill.gui["image"].startswith("data:image/svg+xml;base64,")
    assert skill.clocks and skill.can_converse()


def test_a_way_is_queued_at_once_and_quietly(skill):
    skill.handle_play(say("play the worm"))
    said = len(skill.said)
    assert heard(skill, "up") and skill.game.g["queue"] == ["up"]
    assert heard(skill, "go left") and skill.game.g["queue"] == ["up", "left"]
    assert heard(skill, "banana") and len(skill.said) == said


def test_the_clock_crawls_until_the_last_life(skill):
    """Nobody steers: the worm crawls into the fence three times, and the points are a record."""
    skill.handle_play(say("play the worm"))
    skill.game.g["points"] = 30
    skill._run()
    text = " ".join(skill.said)
    assert "Ready, set, go!" in text and "Ouch! Lives left: 2." in text and "Ouch! Lives left: 1." in text
    assert "That was your last life. You got 30 points" in text and "That's a new record!" in text
    assert skill.game is None and skill._load_game() is None and skill.best() == 30
    assert sent(skill, "recognizer_loop:state.get")
    skill.handle_play(say("play the worm"))
    skill._run()
    assert "The record is 30 points." in skill.said[-1]


def test_stop_saves_and_play_carries_on(skill):
    skill.handle_play(say("play the worm"))
    skill.game.g["points"] = 40
    heard(skill, "stop playing")
    assert skill.game is None and skill.said[-1] == "Your game is saved. Say play The Worm to carry on."
    skill.handle_play(say("play the worm"))
    assert skill.said[-1].startswith("Welcome back to The Worm. You have 40 points and 3 lives")
    skill.handle_play(say("start the worm over"))
    assert skill.game.g["points"] == 0


def test_where_is_the_apple_and_the_score(skill):
    skill.handle_play(say("play the worm"))
    g = skill.game.g
    g["worm"][0], g["apple"] = [5, 5], [5, 9]
    heard(skill, "where is the apple")
    assert skill.said[-1] == "The apple is 4 down."
    heard(skill, "what's my score")
    assert skill.said[-1] == "You have 0 points and 3 lives, and the worm is 3 long."


def test_pause_and_ready(skill):
    skill.handle_play(say("play the worm"))
    heard(skill, "pause")
    assert skill.paused
    assert heard(skill, "up") and skill.game.g["queue"] == []
    heard(skill, "ready")
    assert not skill.paused


def test_spoken_help_for_a_device_without_a_screen(skill):
    skill.settings["spoken_warnings"] = True
    skill.handle_play(say("play the worm"))
    g = skill.game.g
    g["worm"] = [[5, 5], [4, 5], [3, 5]]
    g["apple"] = [6, 5]
    skill._countdown = lambda: True
    g["lives"] = 1
    skill._crawl()
    assert any(s.startswith("The apple is") for s in skill.said)
    assert "Watch out!" in skill.said


def test_ocp_finds_the_game(skill):
    from ovos_utils.ocp import MediaType
    found = skill.search_worm("the worm", MediaType.GAME)
    assert len(found) == 1 and found[0].uri == "worm:game" and found[0].match_confidence == 100
    assert skill.search_worm("bohemian rhapsody", MediaType.GAME) == []


def test_the_control_panel_page(skill):
    page = json.loads((ROOT / "controlpanel.json").read_text())
    assert page["bus"] == "ovos.worm." and (ROOT / page["icon"]).exists()
    wanted = {v for v in json.dumps(page).split('"') if v.startswith("worm.")}
    for lang in [d.name for d in (ROOT / "locale").iterdir()]:
        texts = json.loads((ROOT / "locale" / lang / "controlpanel.json").read_text())
        assert wanted <= set(texts), (lang, wanted - set(texts))
    answers = []
    skill.bus.on("ovos.worm.status.response", lambda m: answers.append(m.data))
    skill.bus.emit(Message("ovos.worm.status", {}))
    assert answers[-1] == {"saved": False, "playing": False, "best": 0}
    skill.start()
    skill.bus.emit(Message("ovos.worm.status", {}))
    assert answers[-1]["playing"] and answers[-1]["length"] == 3
    skill.bus.emit(Message("ovos.worm.reset", {}))
    skill.bus.emit(Message("ovos.worm.status", {}))
    assert answers[-1]["saved"] is False


def test_show_the_rules(skill):
    """Like the board games: the rules as a page of their own, read aloud - the worm holds still until "ready"."""
    skill.handle_play(say("play the worm"))
    image = skill.gui["image"]
    heard(skill, "show the rules")
    assert skill.paused and skill.gui["image"] != image
    assert any(text.startswith("Steer the hungry worm") for text in skill.said)
    heard(skill, "ready")
    assert not skill.paused
