# The hack files

Everything about your hack goes in `hack/`, as JSON, **by name** and **only where it differs from an
official game**. `python3 scripts/build_pack.py` turns that folder into a pack. You never write ids or
any of Dexter's own file shapes.

| File | Says | Needed |
|---|---|---|
| [`pack.json`](#packjson) | what the pack is, which official game it starts from, credits | yes |
| [`pokemon.json`](#pokemonjson) | Pokémon that differ; new Pokémon | no |
| [`moves.json`](#movesjson) | moves that differ; new moves; moves the hack lacks | no |
| [`abilities.json`](#abilitiesjson) | abilities whose text differs; new abilities | no |
| [`machines.json`](#machinesjson) | which move each TM and HM teaches | no |
| [`learnsets.json`](#learnsetsjson) | move lists that differ | no |
| [`evolutions.json`](#evolutionsjson) | evolutions that differ | no |
| [`encounters.json`](#encountersjson) | where Pokémon are found | no |
| [`items.json`](#itemsjson) | items that differ; new items; items the hack lacks | no |
| [`notes.md`](#notesmd) | what the pack does not cover, and your guesses | no |

A file you leave out changes nothing. `hack/` as shipped is a small invented example that uses every
feature once: read it beside this page.

## Rules for every file

- **Names are the English names Dexter shows.** Look a thing up in Dexter and copy its name. Case,
  spaces and punctuation are forgiven (`"farfetchd"` finds Farfetch’d); a name that is not found is an
  error with the nearest names suggested.
- **Forms have their own names**, the ones in Dexter's list with Forms switched on: `"Alolan Raichu"`,
  `"Galarian Meowth"`, `"Hisuian Typhlosion"`, `"Mega Charizard X"`, `"Attack Deoxys"`, `"Heat Rotom"`,
  `"Gigantamax Pikachu"`. The bare name is the default form (`"Deoxys"` is the Normal Forme).
- **A few official things share a name** (four Pokémon, the physical and special halves of Z-Moves,
  some key items). The name alone means the lowest id; to mean another write its id as `"#10181"`.
  `--show` prints ids.
- **New things** have `"new": true` and are then usable by name in every file. Their ids are given by
  the build and kept in `ids.json`: commit that file, never edit it, and do not rename a new thing
  once a pack is published (a new name is a new id).
- **`null` removes**: a move, an item, a machine, an evolution, a place.
- **Text is plain.** No HTML or Markdown. `<` and `>` are swapped out.
- Keys that start with `$` are not entries: `$schema` (lets an editor check the file as you type),
  `$comment` (a note to yourself), `$replace` (see machines and encounters).
- Every file has a schema in `schema/`. The build checks the same rules and reports all problems at
  once, each with its file, its entry and what to do.

## What "inherited" means

Two settings in `pack.json` decide what an unchanged thing looks like.

**`gen`** is the generation whose rules the hack follows. Anything that has changed over the years is
taken as it was in that generation:

| | Inherited as of `gen` |
|---|---|
| A Pokémon's types, base stats, abilities | yes. No abilities before Gen 3, no hidden abilities before Gen 5, no Fairy type before Gen 6, one Special stat value in Gen 1. |
| A move's type, power, accuracy, PP, priority, effect chance, target, category, effect line, in-game description | yes. Before Gen 4 the category follows the type. |
| An ability's in-game description and effect | yes |
| The type chart | yes |
| Which moves and abilities exist | every one introduced up to `gen`, plus any that a move list or hack file uses |

"As of Gen N" means: in the base game if the base game is of that generation, otherwise in that
generation's last main pair: Yellow, Crystal, Emerald, HeartGold / SoulSilver, Black 2 / White 2,
Omega Ruby / Alpha Sapphire, Ultra Sun / Ultra Moon, Sword / Shield, Scarlet / Violet. The build's
first lines and `--show` name the game used.

**`base`** is the official game the hack is built on. Lists and content come from it:

| | Inherited from `base` |
|---|---|
| The roster | every Pokémon and form the base game has (change with `roster`) |
| Move lists (level-up, machine, tutor, egg) | the base game's. A Pokémon the base game lacks takes the list of the earliest later game it is in; failing that, the latest earlier one. The build says how many did. |
| TMs and HMs | the base game's numbers and moves. An inherited machine move is kept only while that move is still on a machine. |
| Encounters | the base game's, its two versions merged (a row in only one is marked "· FireRed only"). `"$replace": true` in `encounters.json` drops them all, which is what most hacks want. |
| Held items | the base game's (the higher chance where its versions differ) |
| Items | the items the base game has |
| Pokédex text, regional dex numbers | the base game's; none for a Pokémon it lacks |

**Not tracked per game by Dexter**, so always today's official values: catch rate, gender ratio, egg
groups, growth rate, friendship, egg cycles, EV yield, base experience, height, weight, genus, and
**evolution conditions** (Dexter has one sentence per evolution covering every game, e.g. "Level up at
Eterna Forest, … or Use Leaf Stone"). Restate in `evolutions.json` any that read wrongly for your hack.

To see what one thing ended up as and why: `python3 scripts/build_pack.py --show "Butterfree"` (a
Pokémon, move, ability, item or machine label; repeat `--show` for several).

## pack.json

```json
{
  "$schema": "../schema/pack.schema.json",
  "id": "example",
  "name": "Example Version",
  "short": "Ex",
  "version": "1.0",
  "vg": 1999,
  "gen": 3,
  "base": "firered-leafgreen",
  "calc": false,
  "catch": false,
  "description": "One sentence for the pack's page.",
  "roster": {"include": ["Munchlax"], "exclude": ["Attack Deoxys", "Defense Deoxys"]},
  "credits": [{"what": "Base stats and learnsets", "who": "Author", "url": "https://…", "terms": "MIT"}]
}
```

| Field | Meaning |
|---|---|
| `id` | Lower-case letters, digits, `-`; at most 32. Names the file. A user adding a pack with the same id replaces their old one, which is how updates work, so never change it. |
| `name`, `short` | Full name; label for the game button (5 characters at most). |
| `version` | The hack version the data describes. |
| `vg` | The pack's game id: a number from 1000 to 199999. Pick one no other pack you know uses (Unbound has 1001). |
| `gen` | 1–9. See above. |
| `base` | One of: `red-blue`, `yellow`, `gold-silver`, `crystal`, `ruby-sapphire`, `emerald`, `firered-leafgreen`, `diamond-pearl`, `platinum`, `heartgold-soulsilver`, `black-white`, `black-2-white-2`, `x-y`, `omega-ruby-alpha-sapphire`, `sun-moon`, `ultra-sun-ultra-moon`, `sword-shield`, `brilliant-diamond-shining-pearl`, `scarlet-violet`. (`python3 scripts/build_pack.py --list games`) |
| `calc` | `true` when the hack's battles follow the rules of the generation in `gen`: the damage calculator then works from the pack's own stats, types and move values. A new move does damage from its power, type and category only; a new ability is left out of the sum unless it is a `like` copy. `false` when the damage formula is the hack's own. |
| `catch` | The catch calculator: `false` (none), `true` (the official capture rules of `gen`), or an engine's own routine by name. Dexter has `"cfru"` (Complete Fire Red Upgrade). Find out from the hack's source or documentation which it is; when you can't, `false`. |
| `mech` | Optional, with `calc`: which of Z-Moves, Dynamax and Terastallizing the hack has, e.g. `["z", "max"]`. Without it, the one its generation had. |
| `description` | Optional. One sentence, shown on the page. |
| `roster` | Optional. `up_to_gen: N` starts from every Pokémon and form found in an official game of generation N or earlier, instead of from the base game. `include` adds official Pokémon by name; `exclude` removes. A form needs its default form: the build adds a missing one and refuses an excluded one. New Pokémon are in automatically. |
| `credits` | One per source: `what` you took, `who` made it, `url`, `terms`. Required, at least one. The build adds PokéAPI / Pokémon Showdown / Dexter and the Pokémon notice itself. |
| `page`, `repo` | Optional. The pack file's public https address and the source repository's, when not the GitHub Pages defaults. |

## pokemon.json

```json
{
  "Butterfree": {
    "types": ["Bug", "Psychic"],
    "stats": {"sp_atk": 95, "speed": 85},
    "abilities": ["Compound Eyes", "Dust Cloud"],
    "held_items": [{"item": "Silver Powder", "chance": 50}]
  },
  "Testadon": {
    "new": true,
    "types": ["Normal", "Ground"],
    "stats": {"hp": 125, "attack": 100, "defense": 80, "sp_atk": 85, "sp_def": 75, "speed": 55},
    "abilities": ["Serene Grace", "Thick Hide"],
    "catch_rate": 45, "female_percent": 50, "egg_groups": ["Field"], "growth": "medium",
    "sprite_of": "Dunsparce"
  }
}
```

| Field | Meaning |
|---|---|
| `types` | One or two type names. Replaces both. |
| `stats` | `hp`, `attack`, `defense`, `sp_atk`, `sp_def`, `speed`. Give only those that change. |
| `abilities` | The one or two ordinary abilities. Replaces them; the hidden one is untouched. |
| `hidden_ability` | A name, or `null` for none. |
| `held_items` | `[{"item", "chance"}]`, chance in percent. Replaces the list; `[]` for none. The item must be in the pack (see items.json). |
| `ev_yield` | Same keys as `stats`, 0–3; stats not given are 0. |
| `base_exp`, `height_m`, `weight_kg` | Numbers. |
| `catch_rate`, `female_percent`, `egg_groups`, `growth`, `friendship`, `egg_cycles`, `genus`, `dex_text`, `legendary`, `mythical`, `baby` | Belong to the species: set them on the default form. `female_percent` is 0, 12.5, 25, 50, 75, 87.5, 100, or `null` for genderless. `growth` is `slow`, `medium`, `fast`, `medium slow`, `erratic` or `fluctuating`. |
| `new` | `true` for a Pokémon the official games lack. Then `types`, all six `stats` and `abilities` are required. Unset species data defaults to catch rate 45, 50% female, Undiscovered, medium, with a warning. It has no moves until `learnsets.json` gives it some. |
| `form_of` | New only: makes it a form of that Pokémon instead of a species of its own (shown under Forms; shares its species data). |
| `form` | New only: form label, e.g. `"Delta Form"`. |
| `sprite_of` | New only: an official Pokémon whose picture stands in. Without it the picture is blank. |

A Pokémon named here must be in the roster. Changing a Pokémon does not change its other forms.

## moves.json

```json
{
  "Cut": {"type": "Grass", "power": 60, "accuracy": 100},
  "Sample Strike": {
    "new": true, "type": "Ground", "category": "physical", "power": 85, "accuracy": 95, "pp": 10,
    "effect_chance": 20,
    "effect": "Has a 20% chance to lower the target's Speed by one stage.",
    "description": "An invented move. It may lower the foe's Speed.",
    "flags": ["contact", "protect", "mirror"]
  },
  "Tackle": null
}
```

| Field | Meaning |
|---|---|
| `type` | A type name. |
| `category` | `physical`, `special` or `status`. |
| `power`, `accuracy` | A number, or `null` (no power / varies; never misses). |
| `pp`, `priority` | Numbers. |
| `effect_chance` | Percent chance of the added effect, or `null`. |
| `target` | Free text. Dexter's wording: "Selected Pokémon", "All opponents", "All other Pokémon", "User", "User and allies", "Entire field" … |
| `effect` | What it does, in one line. This is what every list shows. |
| `description` | The in-game description, shown on the move's page. |
| `flags` | Replaces the flags: `contact`, `sound`, `punch`, `bite`, `pulse`, `bullet`, `slicing`, `wind`, `powder`, `dance`, `charge`, `recharge`, `defrost`, `bypasssub`, `protect`, `reflectable`, `snatch`, `mirror`, `gravity`, `heal`. |
| `new` | `true` for a new move. Then `type`, `category`, `pp` and one of `effect` / `description` are required. |

`null` takes an official move out of the pack and out of every inherited move list. `{}` on an
official move newer than `gen` brings it in (so does using it anywhere). **If a changed move's effect
changes, restate `effect`**: the inherited line describes the official move.

## abilities.json

```json
{
  "Thick Hide": {"new": true, "effect": "Halves the damage taken from Fire- and Ice-type moves.",
                 "description": "Its hide blocks heat and cold."},
  "Dust Cloud": {"new": true, "like": "Shield Dust"},
  "Serene Grace": {"description": "Promotes added effects."}
}
```

| Field | Meaning |
|---|---|
| `effect` | One line: shown in lists. |
| `details` | The longer text under "Effect" on the ability's page. |
| `description` | The in-game description. |
| `new` | `true` for a new ability. Needs `effect`, or `like`. |
| `like` | New only: an official ability it works exactly like (a renamed copy). Text not given is taken from that ability, with "Works like …" in front. |

Who has an ability is said in `pokemon.json`.

## machines.json

```json
{
  "TM34": {"move": "Sample Strike", "learners": ["Sandshrew", "Sandslash", "Dunsparce", "Testadon"]},
  "TM05": {"move": "Rock Slide", "learners": "official"},
  "TM50": null
}
```

Label → move. Labels are as shown: `TM05`, `TM112`, `HM03`. Machines not mentioned are the base
game's; `"$replace": true` forgets the base game's and keeps only this file's. `null` removes one.
A move can be on one machine only.

The value is a move name, or `{"move", "learners"}`:

- no `learners`: only Pokémon that list the move under `machine` in `learnsets.json` learn it;
- a list of Pokémon names: these do, as well;
- `"official"`: every Pokémon in the roster that learns the move by TM, HM **or tutor** in any
  official game. Convenient, and a guess about your hack: say so in `notes.md`.

When a machine's move changes, Pokémon lose the old move from their machine lists (it is no longer on
a machine) and gain the new one only by the rules above. The build warns about a changed machine
nobody learns.

## learnsets.json

```json
{
  "Butterfree": {
    "level": {"add": [[30, "Psychic"]], "remove": ["Whirlwind"]},
    "tutor": {"add": ["Signal Beam"]}
  },
  "Dunsparce": {"level": [[1, "Rage"], [4, "Defense Curl"], [11, "Glare"]]},
  "Testadon": {"copy": "Dunsparce", "level": {"add": [[0, "Sample Strike"], [48, "Earthquake"]]}}
}
```

Per Pokémon, one entry for each method that changes: `level`, `machine`, `tutor`, `egg`.

- **A list replaces** that method's whole list. `[]` empties it.
- **`{"add": […], "remove": […]}` edits** the inherited list.
- Level-up entries are `[level, "Move"]`; level `0` means "learned on evolving". `remove` takes move
  names and removes the move at every level.
- `machine` entries must be moves that are on a machine in the pack.
- `"copy": "Other Pokémon"` starts from that Pokémon's finished lists (after its own changes) instead
  of this one's inherited lists; other entries then edit the copy. For forms and new Pokémon.

Forms are separate Pokémon with separate lists.

## evolutions.json

```json
{
  "Alakazam": {"from": "Kadabra", "how": "Level 40 or Trade"},
  "Testadon": {"from": "Dunsparce", "how": "Level up knowing Sample Strike"},
  "Steelix": null
}
```

Keyed by the Pokémon evolved **into**: what it evolves `from`, and `how` in plain words. Changes an
existing evolution, adds one, or (`null`) removes one. A Pokémon evolves from one Pokémon only.

Evolutions are between species. For a form, name the default form and say the rest in `how`:
`"Pikachu" → "Raichu"` with `"how": "Use Thunder Stone, or Use Shiny Stone (into Alolan Raichu)"`.

Dexter's wording, to match it: `Level 16`, `Level up with high friendship`, `Use Fire Stone`, `Trade`,
`Trade holding Metal Coat`, `Level up knowing Rollout`, `Level 20 during the night`; alternatives
joined with ` or `.

## encounters.json

```json
{
  "$replace": true,
  "Sample Meadow": {
    "Grass / cave": [
      {"pokemon": "Caterpie", "levels": [3, 5], "rate": 40},
      {"pokemon": "Munchlax", "levels": 4, "rate": 15}
    ],
    "Gift": [{"pokemon": "Eevee", "levels": 5}]
  }
}
```

Place → method → list of Pokémon. `levels` is one level or `[lowest, highest]`; `rate` is the percent
chance, left out when unknown.

- A place in this file replaces that place. Other places are the base game's unless `"$replace": true`
  (then only this file's exist). `"Place": null` removes a base place.
- Method names are yours. Dexter's own, to match: `Grass / cave`, `Surf`, `Old rod`, `Good rod`,
  `Super rod`, `Rock smash`, `Gift`, `Trade`. For variants add to the name: `Grass / cave · Night`.
  A method with "gift" or "trade" in it counts as handed over, not caught.
- The same Pokémon twice under one method is added up (rates summed, levels widened), so a slot table
  can be copied row for row.
- The build warns when a method's rates do not add up to about 100.

## items.json

```json
{
  "Silver Powder": {"price": 500},
  "Sample Charm": {"new": true, "category": "Held items", "description": "It does nothing.",
                   "price": 1000, "icon_of": "Amulet Coin"},
  "Life Orb": {},
  "Tea": null
}
```

| Field | Meaning |
|---|---|
| `description` | The in-game description. |
| `effect` | What it does, in one line. |
| `price` | A number, or `null` for none. |
| `category` | One of Dexter's categories (`python3 scripts/build_pack.py --list categories`): "Held items", "Medicine", "Evolution", "Standard balls", "Gameplay" … Dexter decides what can be held from this. |
| `new` | `true` for a new item. Then `category` and `description` are required. |
| `icon_of` | New only: an official item whose icon stands in. |

`{}` on an official item the base game lacks brings it in with its official data. `null` removes one.
TMs and HMs are not items here: they come from `machines.json`.

## npcs.json

People and places worth knowing: move tutors, in-game trades, gift Pokémon, shops, people who give items, and
items found at a place. **Nothing is inherited**: a hack moves its NPCs, so a pack has the ones written here and
no others. Keyed by any label of your own.

```json
{
  "pond-tutor": {"id": 1, "kind": "tutor", "place": "Example Town", "spot": "House by the pond",
                 "need": "After the first Gym", "moves": {"Sample Strike": 0, "Mimic": 2000}},
  "town-trade": {"id": 2, "kind": "trade", "place": "Example Town", "gives": ["Dunsparce"], "wants": ["Butterfree"]},
  "route-1":    {"id": 5, "kind": "found", "place": "Route 1", "items": {"TM34": "Behind the cut tree", "Potion": null}}
}
```

| Field | |
|---|---|
| `id` | Required. 1–999, unique, **never reused or renumbered**: the app's link to the entry is built from it. |
| `kind` | Required. `tutor`, `trade`, `gift`, `shop`, `item` (a person who gives items) or `found` (items lying at a place; these have a page and show on the item's page, but are not listed among the NPCs). A static encounter is a `gift` with a `note` saying so. |
| `place`, `spot`, `name`, `need`, `note` | Where (required), the building or part of it, the person's name, a condition, anything else. |
| tutor | `moves` {move: cost, 0 when free}; the cost is in `pay` (an item), or `currency` (`"BP"`), or money. `who`: which Pokémon, in words. |
| trade | `gives` [Pokémon], `wants` [Pokémon] or `wants_text`, `level`, `nick`, `item` (held). |
| gift | `gives` [Pokémon], `level`, `egg`, `price` (money, or in `currency`), `item` (held). |
| shop | `items` {item: price} or {item: [price, note]}; `currency` when not money. |
| item, found | `items` {item: a note, or null}. |

A TM or HM is written by its label (`"TM34"`). Every Pokémon, move and item named must be in the pack; the build
says which is not. Sources for this file (location guides, wikis) are rarely complete: say in `notes.md` which
kinds it covers.

## notes.md

Optional. Every line starting with `- ` is shown on the pack's page under **Limits**. Write what the
pack does not cover and every guess you made.

## What the hack files cannot say yet

The pack format has room for these; the hack files do not:

  (Dexter's `npcs.json`). A gift can be listed as an encounter with method `Gift`.
- **Pictures**: a new Pokémon or item borrows an official picture or is blank.
- **A regional Pokédex of the hack's own**, and names in other languages.
- **A new type or a changed type chart.** The chart is the official one for `gen`.
- **Changed battle mechanics.** Describe them in `effect` text. The damage calculator follows official rules for `gen`; a capture routine Dexter doesn't have needs adding to Dexter (see its `docs/PACKS.md`).
- **Evolutions drawn between forms** (said in words instead).
