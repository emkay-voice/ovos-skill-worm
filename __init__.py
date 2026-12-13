# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The Worm: steer a hungry worm by voice.

"Play The Worm" - and a worm crawls through the garden, on and on. Say "up",
"down", "left" or "right" to steer it to the apples; each one makes it longer,
and every fifth a little quicker. Don't crawl into the fence or yourself.

Only OpenVoiceOS' own listening is used: while you play, the listener hears
you without the wake word (its hybrid mode, through ovos-patient-listening),
and what you say comes to the game first (converse). Ways said a little early
wait in a queue. The speed is a setting, so it fits how quickly a device
hears. Made for Emkay, works on any OpenVoiceOS."""
import json
import random
import threading
import time
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_patient_listening import PatientListening
from ovos_utils import classproperty
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType, PlayerState, Playlist
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler, ocp_featured_media, ocp_search
from ovos_workshop.skills.common_play import OVOSCommonPlaybackSkill
from ovos_workshop.skills.converse import ConversationalSkill

from .engine import Game, new_game, normalize
from .picture import compose, data_url
from .rules import rules_url

ICON = "https://raw.githubusercontent.com/emkay-voice/ovos-skill-worm/main/icon.png"
DEFAULTS = {"music": True, "music_volume": 20, "pictures": True, "layout": "auto",
            "listen_during_music": True, "speed": "normal", "spoken_warnings": False}
#: seconds a square at the start; every fifth apple makes it a little quicker
SPEEDS = {"slow": 1.2, "normal": 0.9, "fast": 0.65}
QUICKER, FASTEST = 0.92, 0.55
MUSIC = [{"style": "funk", "tempo": 100, "parts": ["drums", "bass", "guitar", "organ"]},
         {"style": "reggae", "tempo": 120, "parts": ["drums", "bass", "guitar", "organ"]}]
KEEP_LISTENING = 5.0
PAUSE_SECONDS = 180


class WormSkill(PatientListening, ConversationalSkill, OVOSCommonPlaybackSkill):
    """A common play skill too: OCP takes every "play ...", so "play The Worm"
    comes here through OCP's search, as a game (MediaType.GAME)."""

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        self.game = None
        self._music = None
        self._orientation = None
        self._overlay = ""
        self._held = False              # paused by OCP ("pause")
        self._quicker = 1.0             # "faster" / "slower" while playing
        self._stopping = threading.Event()
        self._thread = None
        self._lock = threading.RLock()
        self._shown = False
        kwargs.setdefault("supported_media", list(MediaType))
        kwargs.setdefault("skill_voc_filename", "worm_skill")
        kwargs.setdefault("skill_icon", ICON)
        super().__init__(*args, playback_handler=self._ocp_play, pause_handler=self._ocp_pause,
                         resume_handler=self._ocp_resume, **kwargs)

    def initialize(self):
        self.add_event(f"{self.skill_id}.said", self.handle_said)
        for msg_type, handler in (("status", self.handle_panel_status), ("start", self.handle_panel_start),
                                  ("reset", self.handle_panel_reset), ("stop", self.handle_panel_stop)):
            self.add_event("ovos.worm." + msg_type, handler)
        self.add_event("ovos.phal.sensor", self.handle_sensor)
        threading.Thread(target=self._ask_orientation, daemon=True).start()
        try:
            self.register_ocp_keyword(MediaType.GAME, "game_name", self._words()["names"] + [self._words()["title"]])
        except Exception as e:
            self.log.debug(f"no OCP keywords: {e}")

    # -- the screen: standing or lying -----------------------------------------

    def _ask_orientation(self):
        answer = self.bus.wait_for_response(
            Message("ovos.phal.sensor.get", {"sensor_ids": ["screen_orientation"]}),
            "ovos.phal.sensor.get.response", timeout=3)
        reading = ((answer.data.get("sensors") or {}).get("screen_orientation") or {}) if answer else {}
        if reading.get("state") in ("portrait", "landscape"):
            self._orientation = reading["state"]

    def handle_sensor(self, message):
        data = message.data or {}
        if data.get("sensor_id") == "screen_orientation" and data.get("state") in ("portrait", "landscape"):
            self._orientation = data["state"]        # the next game is drawn that way

    def _portrait(self):
        layout = self._setting("layout")
        if layout in ("portrait", "landscape"):
            return layout == "portrait"
        return self._orientation == "portrait"

    # -- settings and texts --------------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    def _words(self):
        return self.resources.load_json_file("worm.json")

    def _say(self, key, **values):
        text = self._words()["say"][key]
        return (random.choice(text) if isinstance(text, list) else text).format(**values)

    def _match(self, utterance, key):
        said = f" {normalize(utterance)} "
        return any(f" {normalize(w)} " in said for w in self._words()[key])

    def _speak(self, text, wait=True):
        try:
            self.speak(text, wait=wait)
        except TypeError:
            self.speak(text)

    # -- saving ------------------------------------------------------------------------

    def _folder(self):
        folder = Path(self.file_system.path)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _load_game(self):
        try:
            return json.loads((self._folder() / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _save(self):
        game = self.game
        if game and not game.g["lost"]:
            (self._folder() / "game.json").write_text(json.dumps(game.g), encoding="utf-8")
            self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": "game", "value": game.g}))

    def _forget_save(self):
        (self._folder() / "game.json").unlink(missing_ok=True)
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": "game", "value": None}))

    def _synced_game(self):
        answer = self.bus.wait_for_response(Message("ovos.sync.get", {"ns": self.skill_id, "key": "game"}),
                                            "ovos.sync.get.response", timeout=1.5)
        value = answer.data.get("value") if answer else None
        return value if isinstance(value, dict) and value.get("worm") else None

    def best(self):
        try:
            return int(json.loads((self._folder() / "best.json").read_text(encoding="utf-8"))["points"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    def _set_best(self, points):
        (self._folder() / "best.json").write_text(json.dumps({"points": points}), encoding="utf-8")
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": "best", "value": points}))

    # -- playing -------------------------------------------------------------------------

    @intent_handler("play.intent")
    def handle_play(self, message):
        """"Play The Worm", "start The Worm over"."""
        self.start(fresh=self._match(message.data.get("utterance", ""), "restart"))

    def start(self, fresh=False):
        self._halt()
        saved = None if fresh else (self._load_game() or self._synced_game())
        words = self._words()
        if saved and not saved.get("lost") and saved.get("worm"):
            self.game = Game(saved, words)
            opening = self._say("welcome_back") + " " + self.game.score()
        else:
            self.game = Game(new_game(portrait=self._portrait()), words)
            opening = self._say("intro")
        self._quicker = 1.0
        self._held = False
        self._overlay = ""
        self._show()
        self._play_music()
        self._speak(opening)
        self._save()
        self._start_clock()

    def _start_clock(self):
        self._stopping.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _music_on(self):
        return bool(self._setting("music")) and bool(self._setting("listen_during_music"))

    # -- the clock ----------------------------------------------------------------------------

    def _run(self):
        """Crawl on, a life at a time, until the last life is gone or the game is stopped."""
        self.listen_on()
        try:
            while not self._stopping.is_set() and self.game:
                if not self._countdown():
                    break
                events = self._crawl()
                if not events or not self._after_crash(events):
                    break
        except Exception as e:
            self.log.exception(f"the worm stopped: {e}")
            self.end()

    def _countdown(self):
        game = self.game
        if not game:
            return False
        self._overlay = self._words()["say"]["hud_ready"]
        self._show()
        line = self._say("ready")
        if self._setting("spoken_warnings"):
            line = self._say("apple", where=game.where_apple()) + " " + line
        self._speak(line)
        self.keep_listening()
        self._overlay = ""
        return not self._stopping.is_set() and self.game is game

    def _seconds(self, game):
        start = SPEEDS.get(self._setting("speed"), SPEEDS["normal"]) * self._quicker
        return start * max(FASTEST, QUICKER ** game.quicker())

    def _crawl(self):
        """Tick until the worm crashes. Returns that tick's events ([] when stopped)."""
        game = self.game
        listened = time.monotonic()
        paused_at = None
        while game is self.game and not self._stopping.is_set():
            if time.monotonic() - listened > KEEP_LISTENING:
                self.keep_listening()
                listened = time.monotonic()
            if self.paused:
                paused_at = paused_at or time.monotonic()
                if time.monotonic() - paused_at > PAUSE_SECONDS:
                    self._save()
                    self.end()
                    return []
                self._stopping.wait(0.3)
                continue
            if paused_at:
                paused_at = None
                if not self._countdown():
                    return []
            if self._stopping.wait(self._seconds(game)):
                return []
            with self._lock:
                events = game.step()
            self._show()
            if any(e[0] == "crash" for e in events):
                return events
            if self._setting("spoken_warnings"):        # for a device without a screen
                if any(e[0] == "apple" for e in events):
                    self._speak(self._say("apple", where=game.where_apple()))
                elif game.ahead() <= 1:
                    self._speak(self._say("warning"))
            if any(e[0] == "gold" for e in events):
                self._speak(self._say("gold"), wait=False)
        return []

    def _after_crash(self, events):
        """A crash: a life gone - and on with the next, or the game is over."""
        game = self.game
        if not game:
            return False
        if game.g["lost"]:
            points, best = game.g["points"], self.best()
            self._forget_save()
            self._show()
            news = self._say("lost", points=points, apples=game.g["apples"])
            if points > best:
                self._set_best(points)
                news += " " + self._say("new_best")
            elif best:
                news += " " + self._say("best", best=best)
            self._stop_music()
            self._speak(news + " " + self._say("again"))
            self.end(release=False)
            return False
        self._save()
        self._speak(self._say("crash", lives=game.g["lives"]))
        return not self._stopping.is_set() and game is self.game

    # -- what is said while you play -----------------------------------------------------------

    @property
    def paused(self):
        return self.on_break or self._held

    def can_converse(self, message=None):
        return self.game is not None

    def converse(self, message=None):
        """While a game is on, what is said goes to the game first - "down" is the
        worm's, not the volume's. A way is queued right here, in time for the next tick."""
        if not self.game or message is None:
            return False
        utterance = (message.data.get("utterances") or [""])[0]
        game = self.game
        if not self.paused:
            ways = game.ways_in(utterance)
            if ways:
                with self._lock:
                    game.queue(ways)
                return True
        self.bus.emit(message.forward(f"{self.skill_id}.said", {"utterance": utterance}))
        return True

    def handle_said(self, message):
        if self.game:
            self.on_said(message.data.get("utterance", ""))

    def on_said(self, utterance):
        game = self.game
        turn = self.break_turn(utterance, listen=True)   # "pause" ... "ready" (ovos-patient-listening)
        if turn == "break":
            self._show_pause()
            return
        if turn == "back":
            self._held = False
            return
        if turn:
            return
        if self._held and self.is_ready(utterance):
            self._held = False
            return
        if self._match(utterance, "quit"):
            self._save()
            bye = self._say("bye")
            self.end()
            self._speak(bye, wait=False)
            return
        if self._match(utterance, "restart"):
            self._halt()
            self._forget_save()
            threading.Thread(target=self.start, kwargs={"fresh": True}, daemon=True).start()
            return
        if self._match(utterance, "rules_q"):        # a break while the rules are shown and read
            self._show_rules()
            return
        if self._match(utterance, "help"):
            self._show_pause()
            self._speak(self._say("help"))
            self.take_break()
            return
        if self._match(utterance, "where"):
            self._speak(self._say("apple", where=game.where_apple()), wait=False)
            return
        if self._match(utterance, "score"):
            self._speak(game.score(), wait=False)
            return
        if self._match(utterance, "faster"):
            self._quicker = max(0.6, self._quicker * 0.85)
            self._speak(self._say("faster"), wait=False)
            return
        if self._match(utterance, "slower"):
            self._quicker = min(1.6, self._quicker / 0.85)
            self._speak(self._say("slower"), wait=False)
            return

    def _show_rules(self):
        """The rules on the screen as a page of their own, and read aloud, like
        the board games' - the game holds still meanwhile and waits for
        "ready", then the field comes back."""
        self._held = True
        words = self._words()
        rules = words.get("rules_page", [])
        if self._setting("pictures"):
            self.gui["image"] = rules_url(words["title"], rules, self._portrait(), "#0b1f12")
            self.gui["title"] = words["title"]
            self.gui["caption"] = ""
            self.gui["fill"] = "PreserveAspectFit"
            self.gui["background_color"] = "#0b1f12"
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._shown = False
        self._speak(" ".join(rules))
        self.take_break()

    def _show_pause(self):
        self._overlay = self._words()["say"]["hud_pause"]
        self._show()

    # -- stopping ---------------------------------------------------------------------------------

    def _halt(self):
        self._stopping.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=5)
        self._thread = None

    def _leave(self):
        try:
            self.deactivate()
        except Exception:
            pass

    def end(self, release=True):
        self._stopping.set()
        self.game = None
        self._held = False
        self.done_waiting()
        self._leave()
        self._stop_music()
        if release:
            try:
                self.gui.release()
            except Exception:
                pass
            self._shown = False
        self._ocp_stopped()

    def can_stop(self, message=None):
        return bool(self.game)

    def stop(self):
        if self.game:
            self._save()
            bye = self._say("bye")
            self.end()
            self._speak(bye, wait=False)
            return True
        return False

    def shutdown(self):
        self._stopping.set()
        super().shutdown()

    # -- OCP: "play ..." -----------------------------------------------------------------------------

    def _entry(self, confidence):
        return MediaEntry(uri="worm:game", title=self._words()["title"], image=ICON, skill_icon=ICON,
                          playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=confidence)

    @ocp_search()
    def search_worm(self, phrase, media_type=MediaType.GENERIC):
        said = normalize(phrase)
        names = sorted((normalize(n) for n in self._words()["names"]), key=len, reverse=True)
        for n in names:
            if n and f" {n} " in f" {said} ":
                whole = len(n) >= len(said) - 4
                game = media_type in (MediaType.GAME, MediaType.GENERIC)
                confidence = (100 if whole else 90) if game else (80 if whole else 0)
                return [self._entry(confidence)] if confidence else []
        return []

    @ocp_featured_media()
    def featured_worm(self):
        playlist = Playlist(title=self._words()["title"], image=ICON, skill_icon=ICON,
                            playback=PlaybackType.SKILL, media_type=MediaType.GAME, match_confidence=100)
        playlist.add_entry(self._entry(100))
        return playlist

    def _ocp_play(self, message=None):
        threading.Thread(target=self.start, daemon=True).start()

    def _ocp_pause(self, message=None):
        if self.game:
            self._held = True
            self._show_pause()
        return True

    def _ocp_resume(self, message=None):
        self._held = False
        return True

    def _ocp_stopped(self):
        playing = getattr(self, "_playing", None)
        if playing is not None and playing.is_set():
            playing.clear()
            self.bus.emit(Message("ovos.common_play.player.state", {"state": PlayerState.STOPPED}))

    # -- the screen and the music -----------------------------------------------------------------

    def _show(self):
        game = self.game
        if not game or not self._setting("pictures"):
            return
        words = game.words
        with self._lock:
            svg = compose(game.g, words, words["title"], overlay=self._overlay, best=self.best(),
                          portrait=game.g["h"] > game.g["w"])
        self.gui["image"] = data_url(svg)
        if not self._shown:
            self.gui["title"] = words["title"]
            self.gui["caption"] = ""
            self.gui["fill"] = "PreserveAspectFit"
            self.gui["background_color"] = "#0b1f12"
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._shown = True

    def _play_music(self):
        if not self._music_on() or not self.game:
            return
        music = MUSIC[0]
        if music == self._music:
            return
        self._stop_music()
        volume = min(1.0, 0.18 * self._setting("music_volume") / 30)
        data = dict(music, volume=round(volume, 2), lang=self.lang, steady=True)
        threading.Thread(target=self._band, args=(data,), daemon=True).start()
        self._music = music

    def _band(self, data):
        self.bus.wait_for_response(Message("ovos.jamband.background.start", data),
                                   "ovos.jamband.background.start.response", timeout=5)

    def _stop_music(self):
        if self._music:
            self.bus.emit(Message("ovos.jamband.background.stop", {"finish": True}))
            self._music = None

    # -- the control panel -------------------------------------------------------------------------

    def handle_panel_status(self, message):
        g = self.game.g if self.game else self._load_game()
        saved = bool(g and not g.get("lost") and g.get("worm"))
        data = {"saved": saved, "playing": self.game is not None, "best": self.best()}
        if saved:
            data.update({"points": g["points"], "lives": g["lives"], "length": len(g["worm"])})
        self.bus.emit(message.response(data))

    def handle_panel_start(self, message):
        threading.Thread(target=self.start, daemon=True).start()
        self.bus.emit(message.response({"started": True}))

    def handle_panel_reset(self, message):
        if self.game:
            self.end()
        self._forget_save()
        self.bus.emit(message.response({"reset": True}))

    def handle_panel_stop(self, message):
        self.bus.emit(message.response({"stopped": self.stop()}))
