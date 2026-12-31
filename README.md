# Dexter pack template

Turn a ROM hack's data into a pack for [Dexter](https://dexter-db.github.io), the offline Pokédex app:
its Pokémon, moves, abilities, move lists, evolutions, encounters and items, selectable in Dexter like
an official game.

You write down **what your hack changes**, by name, in a few small JSON files. The build does the
rest: it takes everything else from an official game, finds the ids, checks your files and tells you
what is wrong in plain words, and produces the pack and a web page for it. GitHub publishes both.

```json
"Butterfree": {"types": ["Bug", "Psychic"], "stats": {"sp_atk": 95}, "abilities": ["Compound Eyes", "Dust Cloud"]}
```

## From template to published pack

1. **Copy it.** On GitHub: **Use this template** → create your repository (say `dexter-pack-myhack`).
   Clone it. You need Python 3.9 or newer; nothing to install.
2. **Say what the pack is.** Edit `hack/pack.json`: id, name, version, the official game your hack is
   built on (`base`), the generation whose rules it follows (`gen`), and a credit for every source
   you will use. Fill in `CREDITS.md`.
3. **Write the changes.** Replace the example in `hack/` with your hack's data
   ([docs/HACK_FILES.md](docs/HACK_FILES.md) describes each file). Delete the files you do not need, and delete `ids.json` (it holds the example's ids; the build makes yours).
   If a source is machine-readable, write a small script in `importers/` that produces the hack file.
4. **Build and read the output.**
   ```sh
   python3 scripts/build_pack.py
   python3 scripts/check_pack.py dist/*.dexpack
   ```
   The first run downloads Dexter's data (about 16 MB) into `.dexter/`. Fix every error; read every
   warning. Commit `ids.json` if the build changed it.
5. **Check it against the hack.** `python3 scripts/build_pack.py --show "Charizard"` prints what a
   Pokémon, move, ability or item ended up as and where each value came from. Compare a good handful
   with your source. Write what the pack does not cover in `hack/notes.md`.
6. **Publish.** In the repository's **Settings → Pages**, set **Source** to **GitHub Actions** (once).
   Push to `main`. The workflow builds, checks and publishes: the page at
   `https://<you>.github.io/<repo>/`, the pack at `https://<you>.github.io/<repo>/<id>.dexpack`. The
   page's **Add to Dexter** button installs it; so does pasting the pack link under Dexter → gear →
   Packs → Add link.

To try a pack before publishing: Dexter → gear → Packs → Add file → `dist/<id>.dexpack`.

## What is here

| | |
|---|---|
| `hack/` | **Your hack, in JSON.** As shipped: "Example Version", an invented hack that uses every feature once. |
| `hack/pack.json` | Name, version, base game, generation, roster, credits. The one required file. |
| `hack/pokemon.json` | Pokémon that differ (types, stats, abilities, held items …) and new Pokémon. |
| `hack/moves.json`, `abilities.json`, `items.json` | Changed, new and removed moves, abilities, items. |
| `hack/machines.json` | Which move each TM / HM teaches. |
| `hack/learnsets.json` | Move lists: replace a list, or add and remove entries. |
| `hack/evolutions.json` | Changed, added and removed evolutions. |
| `hack/encounters.json` | Place → method → Pokémon. |
| `hack/npcs.json` | Tutors, trades, gifts, shops, item givers and items found at a place. |
| `hack/notes.md` | What the pack does not cover; shown on its page. |
| `schema/` | A JSON Schema per hack file. Editors that understand `$schema` check as you type. |
| `scripts/build_pack.py` | `hack/` → `dist/<id>.dexpack`. Also `--show NAME` and `--list games`. |
| `scripts/check_pack.py` | Checks any `.dexpack` against what Dexter needs. |
| `scripts/build_page.py` | Makes `site/index.html`, the pack's page, and puts the pack beside it. |
| `.github/workflows/pages.yml` | Build, check, publish to GitHub Pages on every push to `main`. |
| `ids.json` | Ids of your new Pokémon, moves, abilities and items. Written by the build; commit it, never edit it. |
| `importers/` | Your scripts that turn a source into hack files, if you write any. |
| `docs/HACK_FILES.md` | **The authoring reference**: every file, every field, what is inherited. |
| `docs/FORMAT.md` | The built pack's format. Only needed to work on the builder. |
| `CREDITS.md` | Template: fill in the placeholders. |
| `AGENTS.md`, `.claude/skills/make-dexter-pack/` | The procedure for an AI agent asked to make a pack. |

## How it decides what is in the pack

- **`base`** (an official game): the roster, move lists, TMs, items, held items and Pokédex text start
  as that game's.
- **`gen`** (a generation): every unchanged Pokémon, move and ability has the types, stats, power and
  text it had in that generation.
- **Your hack files** change, add and remove on top of that. Nothing else is guessed.

The build's summary counts what was inherited, changed and new. `--show` explains any single thing:

```
$ python3 scripts/build_pack.py --show Butterfree
Butterfree  (Pokémon, id 12, species 12)
  types           Bug / Psychic
                  ← hack/pokemon.json
  stats           HP 60  Atk 45  Def 50  SpA 95  SpD 80  Spe 85  (total 415)
                  ← hack/pokemon.json (sp_atk, speed)
  level-up moves  Confusion (1), … Psychic (30), …
                  ← base game (FireRed / LeafGreen); hack/learnsets.json: +1 −1
```

## What a pack cannot hold yet

Pictures for new Pokémon; a regional Pokédex of the
hack's own; new types or a changed type chart; battle rules of the hack's own (the damage calculator follows a generation's official
rules, and the catch calculator the capture routines Dexter has). See the end of [docs/HACK_FILES.md](docs/HACK_FILES.md).

## A real, larger pack

[dexter-pack-unbound](https://github.com/dexter-db/dexter-pack-unbound) is the pack for Pokémon
Unbound ([its page](https://dexter-db.github.io/dexter-pack-unbound/)): 1,121 Pokémon, new abilities,
120 TMs, 122 maps. It predates this template and is built differently: one script reads the game
engine's published C sources directly and writes Dexter's files itself, with no hack files in
between. Look there for how sources are pinned and credited and how gaps are reported; start a new
pack from here.

## Rules

- **No ROMs.** Do not read data out of a ROM, and do not put a ROM or a patch in the repository. Use
  what the hack's makers and community have published.
- **Credit every source**, with its terms, in `pack.json` and `CREDITS.md`. Keep the pack
  non-commercial. Remove what a rights holder asks you to.
- **Do not fill gaps with guesses.** What you do not know stays inherited or absent, and goes in
  `hack/notes.md`.

Scripts and documentation: MIT ([LICENSE](LICENSE)). Data keeps its own terms ([CREDITS.md](CREDITS.md)).
Pokémon is a trademark of Nintendo, Creatures Inc. and GAME FREAK inc.; this is an unofficial fan
project.
