# Importers

A hack file can be written by hand. When a source is machine-readable (a decompilation's data files, a
community dex's JSON, an exported spreadsheet), write a small script here that turns it into the hack
file instead, and keep the script: the pack can then be rebuilt when the source changes, and anyone
can see how each number got there.

Rules for an importer:

- It writes files in `hack/` (`pokemon.json`, `learnsets.json` …) in the shapes of
  [docs/HACK_FILES.md](../docs/HACK_FILES.md). It never writes the pack.
- It names things in English as Dexter shows them. Keep its name fixes in one table at the top
  (`"SPECIES_RAICHU_ALOLAN": "Alolan Raichu"`); the build tells you about every name it cannot find
  and suggests the nearest.
- It writes only what differs from the base game where it can tell; writing everything is also fine
  (an entry equal to the inherited value changes nothing).
- The source is pinned: a commit, a version, or a dated copy. Downloads go to `.sources/` (ignored by
  git). A source with no public address, or that may vanish, is copied into `sources/` with a
  `README.md` saying where it came from, when, and under what terms.
- It only reads its sources. It never runs anything from them, and it never reads a ROM.
- Standard library only, and one command to run it, written in its first lines.

Order of work: run the importer(s), then `python3 scripts/build_pack.py`, then read every error and
warning.
