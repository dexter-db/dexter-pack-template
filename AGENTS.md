# For AI agents

This repository turns a Pokémon ROM hack's published data into a data pack for the Dexter Pokédex app.

If you are asked to make, update or fix a pack here, follow the procedure in
[`.claude/skills/make-dexter-pack/SKILL.md`](.claude/skills/make-dexter-pack/SKILL.md), in order. It
is written for any agent; nothing in it depends on a particular tool.

In short:

- Edit only `hack/` (and `importers/`, `CREDITS.md`, `README.md`). `docs/HACK_FILES.md` is the
  reference for every field. Do not edit `dist/`, `site/`, `.dexter/` or `ids.json` by hand.
- Build and check with:
  ```sh
  python3 scripts/build_pack.py
  python3 scripts/check_pack.py dist/*.dexpack
  python3 scripts/build_pack.py --show "NAME"    # what one thing is, and where each value came from
  ```
- Never read data out of a ROM or commit a ROM or patch. Credit every source with its terms. Do not
  invent data: what the sources do not say stays inherited or absent, and is listed in
  `hack/notes.md`.
- Do not commit, push, create repositories or change settings unless the user asks.
