# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-worm/main/icon.png' card_color='#1A7F3C' width='50' height='50' style='vertical-align:bottom'/> The Worm

> **Alpha** – the first release; it may still change.

**A worm game by voice.** A hungry worm crawls through the garden, on and on. Say *up*, *down*,
*left* or *right* to steer it to the apples – each one makes it longer, and every fifth a little
quicker. Don't crawl into the fence or into yourself. Made for [Emkay](https://emkay.ai), works on
any OpenVoiceOS.

<img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-worm/main/screenshot.png' alt='The Worm on a lying screen' height='300'/> <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-worm/main/screenshot-portrait.png' alt='The Worm on a standing screen' height='300'/>

## Examples

```
"play The Worm"                   "start The Worm over"
"up"  "down"  "left"  "right"     "up left"   (two turns in a row)
"where is the apple?"             "what's my score?"
"faster"  "slower"                "pause" ... "ready"
"help"   "show the rules"          "stop playing"

"spil Ormen", "op", "ned", "venstre", "højre", "hvor er æblet", "pause", "stop spillet"   (Danish)
```

## How it plays

- The worm crawls one square every tick, the way it is going.
- **Up, down, left and right are the screen's ways** – the same words as in
  [Pixman](https://github.com/emkay-voice/ovos-skill-pixman).
- **Say the way a little early.** A way that comes before the worm gets there waits in a queue (up
  to three), and one is taken each tick: *up left* makes two turns in a row. Straight back is not a turn.
- An **apple** makes the worm one longer and is worth 10 points – more as it gets quicker. Every
  fifth apple makes it a little quicker. Now and then a **golden apple** shows for a while: 50 points.
- Crawl into the fence or into yourself and you lose a life; the worm starts again in the middle.
  Three lives. Your best score is kept as the **record**.

## Played by voice, the OpenVoiceOS way

Nothing special is needed on the device: the game uses OpenVoiceOS' own listening.

- **No wake word while you play.** The game asks the listener for its *hybrid* mode (through
  [ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening)) and keeps it
  open while you play; when the game ends, the listener goes back to how it was.
- **Your ways go to the game first** (converse), before any other skill – so *down* is the worm's,
  not the volume's. A way is queued right where it is heard, in time for the next tick.
- **The speed fits the device.** *Slow* is a square every 1.2 seconds, *normal* 0.9, *fast* 0.65 – and
  *faster* and *slower* change it while you play.
- **No screen?** Turn on *Say where the apple is*: after each apple the game says where the next
  one is ("3 to the right and 2 up"), and "watch out!" before a crash. You can always ask *where is the apple?*
- **Pause** or *I need a break* pauses the game, *ready* goes on with *ready, set, go*.

## Saved as you go

The game is saved after every life, and when you stop – on the device and, where a sync plugin
answers `ovos.sync.set` (My Emkay does), for your other devices too. *Play The Worm* goes on where
you were. *Start The Worm over* starts again.

## Pictures and music

A chequered lawn inside a wooden fence, a pink worm with eyes looking the way it goes, red and
golden apples, and a panel with the points, the apples, the record and your lives as hearts. One
plain SVG, drawn every tick, so it shows on every screen. On a standing screen the garden stands too.

The [jam band](https://github.com/emkay-voice/ovos-skill-jamband) plays funk underneath – low, and
never turned down while the game speaks.

## Settings

In the control panel (*The Worm*, under Games): the game on now or the saved one, the record,
play on the device, start over, stop, and change the settings below.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-worm.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `speed` | `"normal"` | `"slow"`, `"normal"` or `"fast"`. Slow suits a device that is slow to hear what is said |
| `pictures` | `true` | Show pictures on the screen |
| `spoken_warnings` | `false` | Say where the apple is, and when the fence is near: for a device without a screen |
| `music` | `true` | Background music from the [jam band](https://github.com/emkay-voice/ovos-skill-jamband) |
| `music_volume` | `20` | How loud the music is, 5–100 |
| `listen_during_music` | `true` | Play the music while you play; your ways are heard over it. Turn it off on a device that hears its own music as words, and the game is quiet |
| `layout` | `"auto"` | `"auto"` (as the screen stands), `"portrait"` or `"landscape"` |

For example, on a device without a screen:

```json
{
  "speed": "slow",
  "spoken_warnings": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work from the next game.

## For developers

The game (`engine.py`) is plain Python with no OVOS in it: `Game(new_game(), words)`,
`game.queue(game.ways_in("up"))`, `game.step()`. The game is a small dict that is saved as JSON;
the skill keeps the clock. The words of each language are in `locale/<lang>/worm.json`.

## Languages

Catalan, Danish, Dutch, English, French, Galician, German, Italian, Norwegian (bokmål), Portuguese
(Brazil and Portugal), Spanish, Swedish and Basque. Everything except English and Danish is machine
translated and only loosely read through by a native Dane – corrections are very welcome.

## Category

**Entertainment**

## Tags

#game #arcade #snake #kids #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-worm/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
