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

"""The game: a worm in a garden - and it keeps on crawling.

Every tick the worm crawls one square the way it is going. You steer it by
voice - "up", "down", "left", "right", the screen's ways - to the apple. Each
apple makes it a little longer, and every fifth one a little quicker. Now and
then a golden apple shows for a while: it is worth more. Crawl into the fence
or into yourself and you lose a life; three lives, and the points are yours.

A way said a little early waits in a queue, and one is taken each tick, so
"up left" makes two turns in a row. Turning straight back is not a turn.

The game is plain data (``g``), so it is saved as JSON. Nothing here speaks,
draws or keeps time: the skill ticks it."""
import random
import re
import unicodedata

DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
BACK = {"up": "down", "down": "up", "left": "right", "right": "left"}
SIZE = {False: (20, 12), True: (12, 20)}   # the garden, lying and standing
LIVES = 3
QUEUE = 3
APPLE, GOLD = 10, 50                       # points
GOLD_EVERY, GOLD_TICKS = 7, 30             # a golden apple after every 7th apple, for 30 ticks
QUICKER_EVERY = 5                          # apples between each step up in speed


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def new_game(seed=None, portrait=False):
    w, h = SIZE[bool(portrait)]
    g = {"seed": random.randrange(1 << 30) if seed is None else seed, "w": w, "h": h,
         "points": 0, "apples": 0, "lives": LIVES, "lost": False, "tick": 0, "gold": None}
    _start(g)
    g["apple"] = _free_square(g, random.Random(g["seed"]))
    return g


def _start(g):
    """The worm in the middle, three squares long, crawling right."""
    x, y = g["w"] // 2 - 2, g["h"] // 2
    g["worm"] = [[x, y], [x - 1, y], [x - 2, y]]
    g["dir"] = "right"
    g["queue"] = []


def _free_square(g, rng):
    taken = {tuple(p) for p in g["worm"]}
    if g.get("apple"):
        taken.add(tuple(g["apple"]))
    if g.get("gold"):
        taken.add(tuple(g["gold"]["pos"]))
    head = g["worm"][0]
    free = [[x, y] for y in range(g["h"]) for x in range(g["w"])
            if (x, y) not in taken and abs(x - head[0]) + abs(y - head[1]) > 2]
    return rng.choice(free) if free else None


class Game:
    """One game, played with one language's words."""

    def __init__(self, g, words):
        self.g = g
        self.words = words

    def quicker(self):
        """How many steps quicker the worm has become (one per five apples)."""
        return self.g["apples"] // QUICKER_EVERY

    # -- what is said ---------------------------------------------------------------

    def ways_in(self, utterance):
        """"up", "go left", "up left" -> the ways, in the order said."""
        said = f" {normalize(utterance)} "
        found = []
        for way, names in self.words["ways"].items():
            for name in names:
                n = normalize(name)
                start = 0
                while n:
                    i = said.find(f" {n} ", start)
                    if i < 0:
                        break
                    found.append((i, i + len(n) + 1, way))
                    start = i + 1
        found.sort(key=lambda t: (t[0], -t[1]))
        out, end = [], -1
        for i, stop, way in found:
            if i >= end:
                out.append(way)
                end = stop
        return out

    def queue(self, ways):
        q = self.g["queue"]
        for way in ways:
            last = q[-1] if q else self.g["dir"]
            if way in (last, BACK[last]) or len(q) >= QUEUE:   # the same way, or straight back: no turn
                continue
            q.append(way)
        return bool(ways)

    # -- a tick ----------------------------------------------------------------------------

    def step(self):
        """The worm crawls one square. Returns what happened, in order:
        ("apple", None), ("gold", None), ("gold_gone", None), ("quicker", n), ("crash", lives), ("lost", None)."""
        g = self.g
        if g["lost"]:
            return []
        g["tick"] += 1
        rng = random.Random(g["seed"] * 7919 + g["tick"])
        if g["queue"]:
            g["dir"] = g["queue"].pop(0)
        dx, dy = DIRS[g["dir"]]
        head = [g["worm"][0][0] + dx, g["worm"][0][1] + dy]
        events = []
        growing = head == g["apple"] or (g["gold"] and head == g["gold"]["pos"])
        body = g["worm"] if growing else g["worm"][:-1]          # the tail moves on, unless it grows
        if not (0 <= head[0] < g["w"] and 0 <= head[1] < g["h"]) or head in body:
            g["lives"] -= 1
            events.append(("crash", g["lives"]))
            if g["lives"] <= 0:
                g["lost"] = True
                events.append(("lost", None))
            else:
                _start(g)
                if g["apple"] in g["worm"]:
                    g["apple"] = _free_square(g, rng)
            return events
        g["worm"].insert(0, head)
        if head == g["apple"]:
            g["apples"] += 1
            g["points"] += APPLE * (1 + self.quicker())
            events.append(("apple", None))
            g["apple"] = _free_square(g, rng)
            if g["apples"] % QUICKER_EVERY == 0:
                events.append(("quicker", self.quicker()))
            if g["apples"] % GOLD_EVERY == 0 and not g["gold"]:
                pos = _free_square(g, rng)
                if pos:
                    g["gold"] = {"pos": pos, "left": GOLD_TICKS}
                    events.append(("gold", None))
        elif g["gold"] and head == g["gold"]["pos"]:
            g["points"] += GOLD
            g["gold"] = None
            events.append(("golden", None))
        else:
            g["worm"].pop()
        if g["gold"]:
            g["gold"]["left"] -= 1
            if g["gold"]["left"] <= 0:
                g["gold"] = None
                events.append(("gold_gone", None))
        return events

    # -- for a voice without a screen ------------------------------------------------------

    def ahead(self):
        """Free squares straight ahead before the fence or the worm itself."""
        g = self.g
        dx, dy = DIRS[g["dir"]]
        x, y = g["worm"][0]
        body = {tuple(p) for p in g["worm"][:-1]}
        n = 0
        while 0 <= x + dx < g["w"] and 0 <= y + dy < g["h"] and (x + dx, y + dy) not in body:
            x, y, n = x + dx, y + dy, n + 1
        return n

    def where_apple(self):
        """"3 to the right and 2 up" - from the worm's head to the apple."""
        g = self.g
        if not g["apple"]:
            return ""
        hx, hy = g["worm"][0]
        ax, ay = g["apple"]
        parts = []
        if ax != hx:
            parts.append(self.say("steps", n=abs(ax - hx), way=self.words["way"]["right" if ax > hx else "left"]))
        if ay != hy:
            parts.append(self.say("steps", n=abs(ay - hy), way=self.words["way"]["down" if ay > hy else "up"]))
        return f" {self.words['say']['and']} ".join(parts)

    # -- words ---------------------------------------------------------------------------------

    def say(self, key, **values):
        text = self.words["say"][key]
        if isinstance(text, list):
            text = random.choice(text)
        return text.format(**values)

    def says(self, utterance, key):
        said = f" {normalize(utterance)} "
        return any(f" {normalize(w)} " in said for w in self.words[key])

    def score(self):
        g = self.g
        return self.say("score", points=g["points"], lives=g["lives"], length=len(g["worm"]))
