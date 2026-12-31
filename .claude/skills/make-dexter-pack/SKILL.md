---
name: make-dexter-pack
description: Turn a Pokémon ROM hack's published data into a Dexter data pack using this template repository. Use when asked to make, update or fix a Dexter pack (.dexpack) for a ROM hack, to translate a hack's stats / moves / learnsets / encounters into the hack/ files, or to publish a pack's page.
---

# Make a Dexter pack for a ROM hack

You write the files in `hack/` (what the hack changes, by name). `scripts/build_pack.py` does the rest.
Never write ids, never edit `ids.json`, never write Dexter's own file shapes. Read
`docs/HACK_FILES.md` before writing any hack file: it is the reference for every field and for what
is inherited.

Do the steps in order. Do not publish before step 7 is written.

## 1. Establish the hack and its sources

Find out, and write down for the report:

- Which hack, and **which version** the data should describe.
- Which official game it is built on and which generation's rules it uses.
- What sources exist, best first: the makers' published source code or decompilation; their
  documentation (changelogs, docs, spreadsheets); a community dex or wiki; the user's own notes.
- For each source: its address, the commit / version / date you use, and its **licence or terms**.
  No licence means all rights reserved: use only with credit, say so, and tell the user.

Hard rules:

- Never extract data from a ROM, a save file or a patch, and never download, ask for or commit one.
- Use published sources only. If the only source is the game itself, stop and tell the user.
- Keep the user's name, usernames, e-mail and file paths out of every file and commit.

## 2. pack.json and CREDITS.md first

Edit `hack/pack.json`: `id` (lower-case, never changed later), `name`, `short` (≤ 5 characters),
`version`, `vg` (1000–199999, not 1001 or 1999), `gen`, `base`, `calc` and `catch` (see `docs/HACK_FILES.md`: `calc: true` only when battles follow `gen`'s
official rules; `catch` is `false`, `true` or an engine's routine such as `"cfru"`, decided from the hack's
source or documentation, never guessed),
`description`, and one `credits` entry per source (`what`, `who`, `url`, `terms`). Replace every
`PLACEHOLDER` in `CREDITS.md`. The takedown contact is the repository's issues page.

## 3. Pick the base game

```sh
python3 scripts/build_pack.py --list games
```

`base` = the official game the hack's ROM is (FireRed hack → `firered-leafgreen`, Emerald hack →
`emerald`). `gen` = the generation whose mechanics and values it uses (a FireRed hack with the
physical/special split, Fairy type and modern stats is `gen` 6 or later, still `base`
`firered-leafgreen`). If the hack has Pokémon from later generations, set
`"roster": {"up_to_gen": N}` or list them under `include`.

Delete the example's other files in `hack/` (keep `pack.json`), delete `ids.json`, then build once
to see the untouched base game:

```sh
python3 scripts/build_pack.py && python3 scripts/check_pack.py dist/*.dexpack
```

## 4. Translate the sources into hack files

One file at a time, in this order: `moves.json`, `abilities.json`, `items.json`, `pokemon.json`,
`machines.json`, `learnsets.json`, `evolutions.json`, `encounters.json`, `npcs.json`. Build after each.
`npcs.json` last: location guides and wikis are its usual source, they are rarely complete, and
nothing in it is inherited, so say in `notes.md` which kinds it covers.

- Machine-readable source (code, JSON, CSV): write an importer in `importers/` that reads it and
  writes the hack file. Read `importers/README.md`. Pin the source (commit SHA or version) in the
  script. Keep the importer in the repository. Only parse sources; never execute them.
- Otherwise write the file by hand from the source.
- Write only what differs from the inherited value when you can tell; check with `--show`.
- Names are Dexter's English names; forms have their own ("Alolan Raichu", "Mega Charizard X").
  Put source-name → Dexter-name fixes in one table. Let the build find the rest: it suggests the
  nearest name for each miss.
- Things the hack adds get `"new": true`. A renamed copy of an ability is `"new": true, "like": "…"`.
- Most hacks need `"$replace": true` in `encounters.json`; hacks that renumber every TM need it in
  `machines.json`.
- All text plain: no HTML, no Markdown.
- **Do not invent data.** If the source does not say, leave the value inherited or absent, and note
  it for step 7. `"learners": "official"` in `machines.json` is a guess: use it only when the source
  has no list, and note it.

## 5. Build; read every error and warning

```sh
python3 scripts/build_pack.py
python3 scripts/check_pack.py dist/*.dexpack
```

All errors are listed at once, each as `file › entry › field: what is wrong. What to do.` Fix them in
the hack file or the importer, never in `dist/`. Then read each warning and either fix it or be able
to say why it is right. Read the summary table: are the inherited / changed / new counts what the
source implies? `check_pack.py` must end with `OK`.

## 6. Verify against the source

Spot-check at least these, each with `--show`, against the source (not against memory):

```sh
python3 scripts/build_pack.py --show "NAME"
```

1. Three Pokémon the hack changes: types, all six stats, abilities.
2. One Pokémon the hack does not change (it must equal the official one for `gen`).
3. One new or regional-form Pokémon, if any.
4. Two full level-up lists.
5. Three machines: label → move, and one Pokémon that should and one that should not learn each.
6. Two changed or new moves: every field.
7. One new or changed ability's text.
8. Two evolutions with unusual conditions.
9. Two places: every Pokémon, level range and rate.
10. One held item and one changed item.

Fix what is wrong and repeat the affected checks. Keep the list of what you checked and the result.

## 7. Write down what is not covered, and every guess

In `hack/notes.md`, one `- ` line each (they appear on the pack's page under Limits): what the pack
does not have (no gifts or trades, encounters only up to some point, items without prices …), which
version of the hack it describes, each assumption (for example `"learners": "official"`), and
anything the sources disagreed on. Update `README.md` to describe this pack instead of the template.

## 8. Publish (only when asked)

```sh
git add -A hack ids.json importers CREDITS.md README.md
```

Commit `ids.json` with the hack files. Pushing to `main` builds, checks and publishes through
`.github/workflows/pages.yml`; the repository needs Settings → Pages → Source: GitHub Actions. Creating
a repository, pushing and changing settings are the user's decisions: ask first. After publishing, the
page is `https://<owner>.github.io/<repo>/` and the pack `…/<id>.dexpack`.

## Report to the user

- Hack, version, base game, gen; each source with its pin and terms.
- The build's summary table and the remaining warnings.
- The facts checked in step 6 and what they showed.
- What is not covered and every guess (the contents of `notes.md`).
- Anything that needs their decision: unlicensed sources, publishing.
