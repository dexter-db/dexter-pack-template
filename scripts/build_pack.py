#!/usr/bin/env python3
"""Build a Dexter data pack from the hack files in hack/.

    python3 scripts/build_pack.py                    # hack/ -> dist/<id>.dexpack
    python3 scripts/build_pack.py --show "Charizard" # print one Pokémon / move / ability / item and where each value came from
    python3 scripts/build_pack.py --list games       # the valid values of "base" (also: types, categories, methods)

The hack files say, by name, only what differs from an official game. Everything else is inherited from
Dexter's own data, which is downloaded once from the live site into .dexter/ (or read from --dexter DIR).
docs/HACK_FILES.md describes every file and field; docs/FORMAT.md the pack that comes out.

Python 3.9+, standard library only.
"""
import argparse, collections, datetime, difflib, gzip, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('--hack', default=os.path.join(ROOT, 'hack'), help='folder with the hack files (default: hack/)')
ap.add_argument('--out', default=os.path.join(ROOT, 'dist'), help='output folder (default: dist/)')
ap.add_argument('--dexter', help="a local copy of Dexter's site/data folder, instead of downloading")
ap.add_argument('--site', default='https://dexter-db.github.io', help="where Dexter's data is downloaded from")
ap.add_argument('--refresh', action='store_true', help="download Dexter's data again")
ap.add_argument('--built', help='build date to stamp, YYYY-MM-DD (default: today, UTC)')
ap.add_argument('--unpacked', action='store_true', help='also write each data file under <out>/<id>/ for reading')
ap.add_argument('--show', action='append', metavar='NAME', help='explain one Pokémon, move, ability or item; nothing is written')
ap.add_argument('--list', choices=['games', 'types', 'categories', 'methods'], help='print the valid names of something and stop')
args = ap.parse_args()

CUSTOM_FROM = 200001
SCHEMAS = os.path.join(ROOT, 'schema')
HACK_FILES = ['pack', 'pokemon', 'moves', 'abilities', 'learnsets', 'machines', 'evolutions', 'encounters', 'items', 'npcs']
# The official games a hack can be based on: identifier -> Dexter's game id (PokéAPI version group).
GAMES = collections.OrderedDict([
    ('red-blue', 1), ('yellow', 2), ('gold-silver', 3), ('crystal', 4), ('ruby-sapphire', 5), ('emerald', 6), ('firered-leafgreen', 7),
    ('diamond-pearl', 8), ('platinum', 9), ('heartgold-soulsilver', 10), ('black-white', 11), ('black-2-white-2', 14), ('x-y', 15),
    ('omega-ruby-alpha-sapphire', 16), ('sun-moon', 17), ('ultra-sun-ultra-moon', 18), ('sword-shield', 20),
    ('brilliant-diamond-shining-pearl', 23), ('scarlet-violet', 25)])
# The game that stands for each generation when the base game is of another one.
GEN_GAME = {1: 'yellow', 2: 'crystal', 3: 'emerald', 4: 'heartgold-soulsilver', 5: 'black-2-white-2', 6: 'omega-ruby-alpha-sapphire',
            7: 'ultra-sun-ultra-moon', 8: 'sword-shield', 9: 'scarlet-violet'}
STATS = ['hp', 'attack', 'defense', 'sp_atk', 'sp_def', 'speed']
CATS = {'status': 1, 'physical': 2, 'special': 3}
FLAGS = ['contact', 'sound', 'punch', 'bite', 'pulse', 'bullet', 'slicing', 'wind', 'powder', 'dance', 'charge', 'recharge', 'defrost',
         'bypasssub', 'protect', 'reflectable', 'snatch', 'mirror', 'gravity', 'heal']
METHODS = {'level': 1, 'egg': 2, 'tutor': 3, 'machine': 4}

ERRORS, WARNINGS = [], []
def err(where, msg): ERRORS.append(f'{where}: {msg}')
def warn(where, msg): WARNINGS.append(f'{where}: {msg}')
def path(*parts):
    out = ''
    for p in parts:
        if isinstance(p, int): out += f'[{p}]'
        else: out += (' › ' if out else '') + str(p)
    return out
def stop_on_errors():
    if not ERRORS: return
    print(f'{len(ERRORS)} problem{"s" if len(ERRORS) != 1 else ""} in the hack files. Nothing was built.\n', file=sys.stderr)
    for e in ERRORS: print('  ' + e, file=sys.stderr)
    for w in WARNINGS: print('  (warning) ' + w, file=sys.stderr)
    sys.exit(1)
def nk(s):
    """Name key: letters and digits only, lower case, é as e. Names match on this when not typed exactly."""
    return re.sub(r'[^a-z0-9%]', '', str(s).lower().replace('é', 'e'))
def plain(t):
    return re.sub(r'\s+', ' ', str(t)).strip().replace('<', '‹').replace('>', '›')
def near(word, options, n=3):
    keys = {nk(o): o for o in options}
    hits = difflib.get_close_matches(nk(word), list(keys), n=n, cutoff=0.72)
    if not hits and len(nk(word)) >= 4: hits = [k for k in keys if nk(word) in k or k in nk(word)][:n]
    return [keys[h] for h in hits]
def did_you_mean(word, options):
    hits = near(word, options)
    return (' Did you mean ' + ' or '.join(f'"{h}"' for h in hits) + '?') if hits else ''

# ------------------------------------------------------------------ reading the hack files
def load_json(fp, label):
    def pairs(ps):
        d = {}
        for k, v in ps:
            if k in d: err(label, f'"{k}" is written twice. Keep one entry and put everything for it there.')
            d[k] = v
        return d
    try:
        with open(fp, encoding='utf-8') as f:
            return json.load(f, object_pairs_hook=pairs)
    except json.JSONDecodeError as e:
        err(label, f'not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}. (A missing or extra comma or quote is the usual cause.)')
    except OSError as e:
        err(label, f'cannot be read: {e}')
    return None

TYPE_OK = {'string': lambda v: isinstance(v, str), 'integer': lambda v: isinstance(v, int) and not isinstance(v, bool),
           'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool), 'boolean': lambda v: isinstance(v, bool),
           'array': lambda v: isinstance(v, list), 'object': lambda v: isinstance(v, dict), 'null': lambda v: v is None}
TYPE_WORD = {'string': 'text in quotes', 'integer': 'a whole number', 'number': 'a number', 'boolean': 'true or false', 'array': 'a list [ ]',
             'object': 'an object { }', 'null': 'null'}
def show(v):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 60 else s[:57] + '…'
def validate(v, sc, where, out):
    """The part of JSON Schema the files in schema/ use. Appends (where, message) to out."""
    if 'oneOf' in sc:
        tries = []
        for alt in sc['oneOf']:
            o = []; validate(v, alt, where, o)
            if not o: break
            tries.append(o)
        else:
            # if the value has the right outer type for one alternative, report that alternative's own problems
            best = next((o for alt, o in zip(sc['oneOf'], tries) if 'type' in alt and any(TYPE_OK[t](v) for t in ([alt['type']] if isinstance(alt['type'], str) else alt['type']))), None)
            if best: out += best
            else: out.append((where, f'{show(v)} is not allowed here. It must be ' + ', or '.join(a.get('description', TYPE_WORD.get(a.get('type'), 'a listed value')) for a in sc['oneOf']) + '.'))
        return
    if 'enum' in sc:
        if v not in sc['enum']:
            out.append((where, f'{show(v)} is not one of the allowed values.' + (did_you_mean(v, [e for e in sc['enum'] if isinstance(e, str)]) if isinstance(v, str) else '')
                        + ' Allowed: ' + ', '.join(str(e) if not isinstance(e, str) else e for e in sc['enum']) + '.'))
        return
    if 'type' in sc:
        ts = [sc['type']] if isinstance(sc['type'], str) else sc['type']
        if not any(TYPE_OK[t](v) for t in ts):
            out.append((where, f'{show(v)} should be ' + ' or '.join(TYPE_WORD[t] for t in ts) + '.')); return
    if isinstance(v, str):
        if len(v) < sc.get('minLength', 0): out.append((where, 'must not be empty.'))
        if len(v) > sc.get('maxLength', 1 << 30): out.append((where, f'"{v}" is longer than {sc["maxLength"]} characters.'))
        if 'pattern' in sc and not re.search(sc['pattern'], v): out.append((where, f'"{v}" does not have the form {sc["pattern"]}.'))
    elif isinstance(v, (int, float)) and not isinstance(v, bool):
        if 'minimum' in sc and v < sc['minimum']: out.append((where, f'{v} is below the lowest value allowed, {sc["minimum"]}.'))
        if 'maximum' in sc and v > sc['maximum']: out.append((where, f'{v} is above the highest value allowed, {sc["maximum"]}.'))
    elif isinstance(v, list):
        if len(v) < sc.get('minItems', 0): out.append((where, f'needs at least {sc["minItems"]} entr{"y" if sc["minItems"] == 1 else "ies"}, has {len(v)}.'))
        if len(v) > sc.get('maxItems', 1 << 30): out.append((where, f'can have at most {sc["maxItems"]} entries, has {len(v)}.'))
        pre = sc.get('prefixItems', [])
        for k, x in enumerate(v):
            if k < len(pre): validate(x, pre[k], path(where, k), out)
            elif isinstance(sc.get('items'), dict): validate(x, sc['items'], path(where, k), out)
    elif isinstance(v, dict):
        props = sc.get('properties', {})
        for r in sc.get('required', []):
            if r not in v: out.append((where, f'"{r}" is missing. ' + (props.get(r, {}).get('description', '') or 'It is required.')))
        for k, x in v.items():
            if k in props: validate(x, props[k], path(where, k), out)
            elif sc.get('additionalProperties') is False:
                out.append((where, f'unknown field "{k}".{did_you_mean(k, [p for p in props if not p.startswith("$")])} Fields: ' + ', '.join(p for p in props if not p.startswith('$')) + '.'))
            elif isinstance(sc.get('additionalProperties'), dict):
                validate(x, sc['additionalProperties'], path(where, k), out)

HACK, BAD = {}, set()   # BAD: entries left out for a shape problem; other files naming them are not blamed for it
for name in HACK_FILES:
    fp = os.path.join(args.hack, name + '.json')
    if not os.path.exists(fp):
        if name == 'pack': err('pack.json', f'not found in {args.hack}. It is the one hack file that is required.')
        HACK[name] = {}
        continue
    before = len(ERRORS)
    data = load_json(fp, name + '.json')
    if data is None or len(ERRORS) > before:
        HACK[name] = {}; continue
    with open(os.path.join(SCHEMAS, name + '.schema.json'), encoding='utf-8') as f:
        schema = json.load(f)
    found = []
    validate(data, schema, name + '.json', found)
    bad = set()
    for where, msg in found:
        err(where, msg)
        m = re.match(re.escape(name + '.json') + r' › ([^›\[]+?)(?: ›|\[|$)', where)
        if m: bad.add(m.group(1))
    # entries with a shape problem are left out of the rest of the checks, so one mistake is reported once
    HACK[name] = {k: v for k, v in data.items() if k not in bad} if isinstance(data, dict) else {}
    BAD |= bad
def entries(name):
    return {k: v for k, v in HACK[name].items() if not k.startswith('$')}
PACK = HACK['pack']

if args.list == 'games':
    print('Values for "base" in pack.json:'); [print('  ' + g) for g in GAMES]; sys.exit(0)
if args.list == 'methods':
    print('Learn methods in learnsets.json: ' + ', '.join(METHODS)); sys.exit(0)

# ------------------------------------------------------------------ Dexter's data
CACHE = args.dexter or os.path.join(ROOT, '.dexter')
def fetch(url):
    req = urllib.request.Request(url, headers={'Accept-Encoding': 'gzip', 'User-Agent': 'dexter-pack-builder'})
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
        return gzip.decompress(b) if r.headers.get('Content-Encoding') == 'gzip' else b
def download():
    os.makedirs(CACHE, exist_ok=True)
    base = args.site.rstrip('/') + '/'
    try:
        files = json.loads(fetch(base + 'data/files.json'))
        want = [f for f in files if re.fullmatch(r'data/(index|meta|moves|chains|avail|breed|items|text|sd|p\d+)\.json', f)]
        print(f"Downloading Dexter's data from {base} ({len(want)} files) into .dexter/ …", file=sys.stderr)
        for f in want:
            b = fetch(base + f); json.loads(b)
            with open(os.path.join(CACHE, os.path.basename(f)), 'wb') as fh: fh.write(b)
        with open(os.path.join(CACHE, 'DOWNLOADED'), 'w') as fh: fh.write(base + '\n')
    except Exception as e:
        sys.exit(f"Could not download Dexter's data from {base}: {e}\nTry again, or point --dexter at a local copy of Dexter's site/data folder.")
if not args.dexter and (args.refresh or not os.path.exists(os.path.join(CACHE, 'DOWNLOADED'))):
    download()
def dex(name, optional=False):
    fp = os.path.join(CACHE, name + '.json')
    if not os.path.exists(fp):
        if optional: return None
        sys.exit(f"{fp} is missing. Run with --refresh to download Dexter's data again" + (' (or check --dexter).' if args.dexter else '.'))
    with open(fp, encoding='utf-8') as f: return json.load(f)
D_IDX, D_META, D_MOVES, D_CHAINS, D_AVAIL, D_BREED = dex('index'), dex('meta'), dex('moves'), dex('chains'), dex('avail'), dex('breed')
D_ITEMS, D_TEXT, D_SD = dex('items'), dex('text', True) or {'m': {}, 'a': {}}, dex('sd', True) or {}
D_BY = {e['i']: e for e in D_IDX}
D_P, D_S = {}, {}
k = 0
while os.path.exists(os.path.join(CACHE, f'p{k}.json')):
    d = dex(f'p{k}')
    D_P.update((int(a), b) for a, b in d['p'].items()); D_S.update((int(a), b) for a, b in d['s'].items()); k += 1
D_VG = {v['i']: v for v in D_META['vgs']}
D_ABIL = {a['i']: a for a in D_META['abil']}
D_MOVE = {m['i']: m for m in D_MOVES}
D_ITEM = {x['i']: x for x in D_ITEMS['list']}
TYPE_ID = {v: int(k) for k, v in D_META['types'].items()}
TYPE_NAME = {v: k for k, v in TYPE_ID.items()}
CAT_ID = {v[0]: int(k) for k, v in D_ITEMS['cat'].items()}
def unrun(r): return {i for a, b in zip(r[::2], r[1::2]) for i in range(a, b + 1)}
def runs(ids):
    out = []
    for i in sorted(set(ids)):
        if out and i == out[-1] + 1: out[-1] = i
        else: out += [i, i]
    return out
if args.list == 'types': print(', '.join(TYPE_ID)); sys.exit(0)
if args.list == 'categories': print('Item categories:\n  ' + '\n  '.join(sorted(CAT_ID))); sys.exit(0)

# ------------------------------------------------------------------ pack.json
if not PACK or any(e.startswith('pack.json') for e in ERRORS): stop_on_errors()
base_slug = PACK.get('base')
if base_slug not in GAMES:
    err('pack.json › base', f'"{base_slug}" is not a game the builder knows.{did_you_mean(str(base_slug), GAMES)} Valid values: ' + ', '.join(GAMES) + '.')
if base_slug not in GAMES: stop_on_errors()
VG, GEN, PID_ = PACK['vg'], PACK['gen'], PACK['id']
BASE = D_VG[GAMES[base_slug]]
SVG = str(VG)
# Values with a history (a move's power, a Pokémon's typing ...) are taken as they were in generation `gen`:
# in the base game itself when it is of that generation, otherwise in the game GEN_GAME names for it.
if BASE['g'] == GEN: RULES = BASE
else:
    RULES = D_VG[GAMES[GEN_GAME[GEN]]]
    if GEN < BASE['g']: warn('pack.json › gen', f'gen {GEN} is older than the base game ({BASE["n"]}, generation {BASE["g"]}). Check that this is meant.')
BASE_N, RULES_N = BASE['n'], RULES['n']
SRC_VALUES = f'official data as of Gen {GEN} ({RULES_N})'
SRC_NOW = 'official data (Dexter has no per-game history for this)'

# where each final value came from, for --show:  WHY[kind][id][field] = text
WHY = collections.defaultdict(lambda: collections.defaultdict(dict))

# ------------------------------------------------------------------ ids for new things
IDS_PATH = os.path.join(ROOT, 'ids.json')
IDS = json.load(open(IDS_PATH, encoding='utf-8')) if os.path.exists(IDS_PATH) else {}
ids_before = dict(IDS)
def custom_id(kind, name):
    key = f'{kind}:{name}'
    if key not in IDS: IDS[key] = max(list(IDS.values()) + [CUSTOM_FROM - 1]) + 1
    return IDS[key]

class Names:
    """Looks names up: exactly as written first, then ignoring case, spaces and punctuation."""
    def __init__(self, what, where_new):
        self.what, self.where_new, self.exact, self.loose = what, where_new, {}, {}
    def add(self, name, i, prefer=False):
        if prefer or name not in self.exact: self.exact[name] = i
        if prefer or nk(name) not in self.loose: self.loose[nk(name)] = i
    def get(self, name):
        if isinstance(name, str) and re.fullmatch(r'#\d+', name) and int(name[1:]) in self.exact.values(): return int(name[1:])
        return self.exact.get(name, self.loose.get(nk(name)))
    def need(self, name, where):
        i = self.get(name)
        if i is None and name not in BAD:
            err(where, f'no {self.what} named "{name}".{did_you_mean(name, self.exact)} {self.where_new}')
        return i

# ------------------------------------------------------------------ moves
def move_at(m, vg):
    """A move as a game had it (Dexter's own rule: apply every change logged after that game)."""
    r = dict(m)
    for o, ch in m.get('h', []):
        if o > vg['o']: r.update(ch)
    if vg['g'] < 4 and r.get('c') != 1 and r.get('t'): r['c'] = 3 if 10 <= r['t'] <= 17 else 2
    note = next((t for o, t in m.get('x', []) if o > vg['o']), None)
    if note: r['e'] = note
    for kk in ('h', 'x', 'crh', 'sch'): r.pop(kk, None)
    return r
def text_at(kind, x, vg):
    rs = D_TEXT.get(kind, {}).get(str(x['i']))
    if not rs: return x.get('f', '')
    t = rs[0][1]
    for o, s in rs:
        if o <= vg['o']: t = s
    return t
MOVES, MOVE_N = {}, Names('move', 'New moves go in moves.json with "new": true.')
for m in sorted(D_MOVES, key=lambda m: m['i']):
    MOVE_N.add(m['n'], m['i'])
h_moves, removed_moves = entries('moves'), set()
for name, e in h_moves.items():
    if e and e.get('new'):
        if MOVE_N.exact.get(name) in D_MOVE: err(path('moves.json', name), f'"new": true, but the official games already have a move called "{name}". Take "new" out to change it, or pick another name.'); continue
        MOVE_N.add(name, custom_id('move', name), prefer=True)
def base_move(i):
    m = move_at(D_MOVE[i], RULES)
    m['f'] = text_at('m', D_MOVE[i], RULES) or m.get('f', '')
    m['g'] = min(m['g'], GEN)
    if not m.get('e'): m['e'] = m.get('f', '')
    for kk in m: WHY['move'][i][kk] = SRC_VALUES
    if m['t'] not in TYPE_NAME:   # Curse was the "???" type until Gen 5; Dexter has no such type
        m['t'] = D_MOVE[i]['t']; WHY['move'][i]['t'] = f'official data, newest games (its type in Gen {GEN} is one Dexter does not have)'
    return m
def use_move(i):
    if i not in MOVES and i in D_MOVE: MOVES[i] = base_move(i)
    return i
for m in D_MOVES:
    if m['g'] <= GEN: use_move(m['i'])
MOVE_F = {'type': 't', 'category': 'c', 'power': 'p', 'accuracy': 'a', 'pp': 'pp', 'priority': 'pr', 'effect_chance': 'ec', 'target': 'tg',
          'effect': 'e', 'description': 'f', 'flags': 'fl'}
for name, e in h_moves.items():
    w = path('moves.json', name)
    i = MOVE_N.get(name)
    if e is None:
        if i is None or i not in D_MOVE: err(w, f'null removes a move, but no official move is named "{name}".{did_you_mean(name, MOVE_N.exact)}'); continue
        MOVES.pop(i, None); removed_moves.add(i); continue
    if e.get('new'):
        if i is None or i in D_MOVE: continue
        for r in ('type', 'category', 'pp'):
            if r not in e: err(w, f'a new move needs "{r}".')
        if not e.get('effect') and not e.get('description'): err(w, 'a new move needs "effect" (one line saying what it does) or "description".')
        MOVES[i] = {'i': i, 'n': name, 't': 1, 'c': 1, 'p': None, 'a': None, 'pp': 1, 'pr': 0, 'ec': None, 'g': GEN, 'tg': 'Selected Pokémon', 'e': '', 'f': ''}
        for kk in MOVES[i]: WHY['move'][i][kk] = 'default for a new move'
        WHY['move'][i]['i'] = 'ids.json'
    else:
        if i is None:
            err(w, f'no move named "{name}".{did_you_mean(name, MOVE_N.exact)} For a move the official games do not have, add "new": true.'); continue
        use_move(i)
        if not e: warn(w, 'nothing is changed here. (An empty entry does bring in a move that is newer than the pack\'s gen.)')
    m = MOVES[i]
    for f, kk in MOVE_F.items():
        if f not in e: continue
        v = e[f]
        if f == 'type': v = TYPE_ID[v]
        elif f == 'category': v = CATS[v]
        elif f == 'flags': v = sum(1 << FLAGS.index(x) for x in set(v))
        elif isinstance(v, str): v = plain(v)
        m[kk] = v; WHY['move'][i][kk] = 'hack/moves.json'
        if f == 'flags' and not v: m.pop('fl', None)
    if e.get('new') or 'effect' in e or 'description' in e:
        if not e.get('effect') and e.get('description') and e.get('new'): m['e'] = m['f']; WHY['move'][i]['e'] = 'hack/moves.json (description; no "effect" given)'
        if not e.get('description') and e.get('effect') and e.get('new'): m['f'] = m['e']; WHY['move'][i]['f'] = 'hack/moves.json (effect; no "description" given)'
    if m['c'] == 1 and m.get('p'): warn(w, f'a status move with power {m["p"]}.')
    if m.get('p') and m['p'] > 250: warn(w, f'power {m["p"]} is higher than any official move\'s.')
def move_ref(name, where):
    i = MOVE_N.need(name, where)
    if i is None: return None
    if i in removed_moves:
        err(where, f'"{name}" is removed in moves.json (null), so it cannot be used here.'); return None
    return use_move(i)

# ------------------------------------------------------------------ abilities
ABILS, ABIL_N = {}, Names('ability', 'New abilities go in abilities.json with "new": true.')
for a in D_META['abil']: ABIL_N.add(a['n'], a['i'])
h_abils = entries('abilities')
for name, e in h_abils.items():
    if e.get('new'):
        if ABIL_N.exact.get(name) in D_ABIL: err(path('abilities.json', name), f'"new": true, but the official games already have an ability called "{name}". Take "new" out to change its text, or pick another name.'); continue
        ABIL_N.add(name, custom_id('ability', name), prefer=True)
def base_abil(i):
    a = dict(D_ABIL[i])
    note = next((t for o, t in a.get('h', []) if o > RULES['o']), None)
    a.pop('h', None)
    if note: a['e'] = a['l'] = note
    a['f'] = text_at('a', D_ABIL[i], RULES) or a.get('f', '')
    a['g'] = min(a['g'], GEN)
    for kk in a: WHY['ability'][i][kk] = SRC_VALUES
    return a
def use_abil(i):
    if i not in ABILS and i in D_ABIL: ABILS[i] = base_abil(i)
    return i
for a in D_META['abil']:
    if a['g'] <= GEN: use_abil(a['i'])
for name, e in h_abils.items():
    w = path('abilities.json', name)
    i = ABIL_N.get(name)
    if e.get('new'):
        if i is None or i in D_ABIL: continue
        like = None
        if 'like' in e:
            li = ABIL_N.need(e['like'], path(w, 'like'))
            if li is not None and li in D_ABIL: like = base_abil(li); use_abil(li)
            elif li is not None: err(path(w, 'like'), f'"{e["like"]}" is itself a new ability; "like" must name an official one.')
        if not e.get('effect') and not e.get('description') and 'like' not in e: err(w, 'a new ability needs "effect" (one line saying what it does), or "like" naming the ability it copies.')
        a = {'i': i, 'n': name, 'g': GEN, 'e': '', 'l': '', 'f': ''}
        WHY['ability'][i].update(i='ids.json', n='hack/abilities.json', g='the pack\'s gen')
        if like:
            a['like'] = like['i']  # the damage calculator treats it as that ability
            a['e'] = f'Works like {like["n"]}.'; a['l'] = f'Works like {like["n"]}. ' + (like.get('l') or like.get('e') or ''); a['f'] = like.get('f', '')
            for kk in 'elf': WHY['ability'][i][kk] = f'hack/abilities.json: like {like["n"]} ({SRC_VALUES})'
        ABILS[i] = a
    else:
        if 'like' in e: err(w, '"like" is only for a new ability ("new": true).')
        if i is None:
            err(w, f'no ability named "{name}".{did_you_mean(name, ABIL_N.exact)} For an ability the official games do not have, add "new": true.'); continue
        use_abil(i); a = ABILS[i]
    for f, kk in (('effect', 'e'), ('details', 'l'), ('description', 'f')):
        if f in e: a[kk] = plain(e[f]); WHY['ability'][i][kk] = 'hack/abilities.json'
    if e.get('new'):
        if not a['f']: a['f'] = a['e']; WHY['ability'][i]['f'] = WHY['ability'][i].get('e', '')
        if not a['e']: a['e'] = a['f']; WHY['ability'][i]['e'] = WHY['ability'][i].get('f', '')
def abil_ref(name, where):
    i = ABIL_N.need(name, where)
    return use_abil(i) if i is not None else None

# ------------------------------------------------------------------ roster
POKE_N = Names('Pokémon', 'New Pokémon go in pokemon.json with "new": true; official ones that the base game lacks go in pack.json › roster › include.')
for e in D_IDX: POKE_N.add(e['n'], e['i'])
h_poke = entries('pokemon')
roster_cfg = PACK.get('roster', {})
in_game = {int(k): unrun(v) for k, v in D_AVAIL['in'].items()}
if 'up_to_gen' in roster_cfg:
    n = roster_cfg['up_to_gen']
    roster = set().union(*[s for vg, s in in_game.items() if vg in D_VG and D_VG[vg]['g'] <= n])
    roster = {p for p in roster if p in D_BY and D_BY[p]['g'] <= n}
    roster_src = f'every Pokémon in an official game up to Gen {n}'
else:
    roster = {p for p in in_game.get(BASE['i'], set()) if p in D_BY}
    roster_src = f'in the base game ({BASE_N})'
why_in = {p: roster_src for p in roster}
for k, name in enumerate(roster_cfg.get('include', [])):
    i = POKE_N.need(name, path('pack.json', 'roster', 'include', k))
    if i is not None:
        if i in roster: warn(path('pack.json', 'roster', 'include', k), f'"{name}" is in the roster already.')
        roster.add(i); why_in[i] = 'pack.json › roster › include'
for k, name in enumerate(roster_cfg.get('exclude', [])):
    i = POKE_N.need(name, path('pack.json', 'roster', 'exclude', k))
    if i is not None:
        if i not in roster: warn(path('pack.json', 'roster', 'exclude', k), f'"{name}" was not in the roster anyway.')
        roster.discard(i)
# a form whose default form is missing brings the default in (FireRed / LeafGreen have Deoxys only in its Attack and Defense Formes)
for i in sorted(roster):
    d = D_BY[i]['s']
    dflt = next((e['i'] for e in D_IDX if e['s'] == d and e.get('d') != 0), None)
    if dflt is not None and dflt not in roster:
        roster.add(dflt); why_in[dflt] = f'added by the build: its form {D_BY[i]["n"]} is in the roster and a species needs its default form'
new_poke = {}
for name, e in h_poke.items():
    w = path('pokemon.json', name)
    if e.get('new'):
        if POKE_N.exact.get(name) in D_BY: err(w, f'"new": true, but the official games already have a Pokémon called "{name}". Take "new" out to change it, or pick another name.'); continue
        for r in ('types', 'stats', 'abilities'):
            if r not in e: err(w, f'a new Pokémon needs "{r}".')
        miss = [s for s in STATS if s not in e.get('stats', {})]
        if 'stats' in e and miss: err(path(w, 'stats'), 'a new Pokémon needs all six stats; missing: ' + ', '.join(miss) + '.')
        i = custom_id('pokemon', name)
        POKE_N.add(name, i, prefer=True); new_poke[i] = name; why_in[i] = 'hack/pokemon.json (new)'
    else:
        for f in ('form_of', 'form', 'sprite_of'):
            if f in e: err(path(w, f), f'"{f}" is only for a new Pokémon ("new": true).')
        i = POKE_N.get(name)
        if i is None: err(w, f'no Pokémon named "{name}".{did_you_mean(name, POKE_N.exact)} For a Pokémon the official games do not have, add "new": true.')
        elif i not in roster:
            err(w, f'"{name}" is an official Pokémon but not in this pack\'s roster. Add it to pack.json › roster › include, or take this entry out.')

# ------------------------------------------------------------------ Pokémon
def types_at(e, gen):
    ks = sorted(int(g) for g in e.get('tp', {}) if int(g) >= gen)
    return list(e['tp'][str(ks[0])]) if ks else list(e['t'])
def stats_at(e, gen):
    b = list(e['b'])
    for g in sorted((int(g) for g in e.get('bp', {}) if int(g) >= gen), reverse=True):
        for k2, v in e['bp'][str(g)].items():
            if int(k2) == 6: b[3] = b[4] = v
            else: b[int(k2)] = v
    return b
def abils_at(e, det, gen):
    if gen < 3: return []
    slots, k2 = {}, 1
    for a, h in det['ab']:
        slots[3 if h else k2] = [a, h]
        if not h: k2 += 1
    for g in sorted((int(g) for g in e.get('ap', {}) if int(g) >= gen), reverse=True):
        for s, v in e['ap'][str(g)].items(): slots[int(s)] = v
    return [[a, h] for s, (a, h) in sorted(slots.items()) if a and a in D_ABIL and D_ABIL[a]['g'] <= gen and (not h or gen >= 5)]

ITEM_N = Names('item', 'New items go in items.json with "new": true.')
POKE = {}   # id -> working record
for i in sorted(roster):
    e, det = D_BY[i], D_P[i]
    r = {'i': i, 's': e['s'], 'n': e['n'], 't': types_at(e, GEN), 'g': min(e['g'], GEN), 'b': stats_at(e, GEN), 'ab': abils_at(e, det, GEN), 'x': e.get('x', -1)}
    for kk in ('f', 'd', 'j'):
        if kk in e: r[kk] = e[kk]
    r.update(h=det.get('h'), w=det.get('w'), bx=det.get('bx'), ev=list(det.get('ev', [0] * 6)))
    for kk in ('t', 'b', 'ab'): WHY['pokemon'][i][kk] = SRC_VALUES
    for kk in ('h', 'w', 'bx', 'ev'): WHY['pokemon'][i][kk] = SRC_NOW
    for a, _ in r['ab']: use_abil(a)
    POKE[i] = r
for i, name in new_poke.items():
    e, w = h_poke[name], path('pokemon.json', name)
    r = {'i': i, 's': i, 'n': name, 't': [1], 'g': GEN, 'b': [1] * 6, 'ab': [], 'x': -1, 'h': None, 'w': None, 'bx': None, 'ev': [0] * 6, 'new': True}
    if 'form_of' in e:
        b = POKE_N.need(e['form_of'], path(w, 'form_of'))
        if b is not None and b not in POKE: err(path(w, 'form_of'), f'"{e["form_of"]}" is not in this pack\'s roster.')
        elif b is not None:
            r['s'], r['d'] = POKE[b]['s'], 0
            if 'j' in POKE[b]: r['j'] = POKE[b]['j']
    if 'form' in e: r['f'] = plain(e['form'])
    if 'sprite_of' in e:
        b = POKE_N.need(e['sprite_of'], path(w, 'sprite_of'))
        if b in D_BY: r['x'] = D_BY[b].get('x', -1); WHY['pokemon'][i]['x'] = f'hack/pokemon.json: sprite of {D_BY[b]["n"]}'
        elif b is not None: err(path(w, 'sprite_of'), f'"{e["sprite_of"]}" is a new Pokémon and has no picture; name an official one.')
    POKE[i] = r
# species: default rows and species-wide data
by_species = collections.defaultdict(list)
for i in sorted(POKE): by_species[POKE[i]['s']].append(POKE[i])
SPECIES = {}
for sid, rs in by_species.items():
    if not any(r.get('d') != 0 for r in rs):
        err('pack.json › roster › exclude', f'{", ".join(r["n"] for r in rs)}: still in the roster, but the default form of the species is excluded. Exclude these too, or keep the default form.')
        continue
    ds = D_S.get(sid)
    if ds:
        s = {'g': min(ds.get('g', GEN), GEN), 'gr': ds.get('gr'), 'cr': ds.get('cr'), 'hp': ds.get('hp'), 'hc': ds.get('hc'), 'gw': ds.get('gw'),
             'eg': list(ds.get('eg', [])), 'ge': ds.get('ge', ''), 'nm': {}, 'lg': ds.get('lg', 0), 'my': ds.get('my', 0), 'bb': ds.get('bb', 0)}
        for kk in s: WHY['species'][sid][kk] = SRC_NOW
        # Pokédex text and regional numbers: the base game's
        fl = next((ds['fl'][str(v)] for v in BASE['v'] if str(v) in ds.get('fl', {})), None)
        s['fl'] = {SVG: fl} if fl else {}
        WHY['species'][sid]['fl'] = f'base game ({BASE_N})' if fl else f'none: {BASE_N} has no entry for it'
        dn = D_META.get('dx', {}).get(str(BASE['i']), [])
        s['dx'] = [d for d in ds.get('dx', []) if d[0] in dn]
        s['eg_ids'] = list(D_BREED['s'].get(str(sid), [[], 0])[0])
    else:
        s = {'g': GEN, 'gr': 4, 'cr': 45, 'hp': 70, 'hc': 20, 'gw': 'medium', 'eg': ['Undiscovered'], 'ge': '', 'nm': {}, 'lg': 0, 'my': 0, 'bb': 0, 'fl': {}, 'dx': [], 'eg_ids': [15]}
        for kk in s: WHY['species'][sid][kk] = 'default for a new Pokémon'
    SPECIES[sid] = s
if len(SPECIES) != len(by_species): stop_on_errors()   # the rest cannot be checked without every species' default form
default_of = {sid: next(r for r in rs if r.get('d') != 0) for sid, rs in by_species.items()}
EGG_ID = {v: int(k) for k, v in D_BREED['g'].items()}
SPECIES_F = ('catch_rate', 'female_percent', 'egg_groups', 'growth', 'friendship', 'egg_cycles', 'genus', 'dex_text', 'legendary', 'mythical', 'baby')

# ------------------------------------------------------------------ items (needed for held items and machines)
def item_in_base(x):
    if 'tm' in x: return any(BASE['i'] in t[1:] for t in x['tm'])
    k2 = D_ITEMS.get('vgs', []).index(BASE['i']) if BASE['i'] in D_ITEMS.get('vgs', []) else -1
    return bool(x.get('v', 0) >> k2 & 1) if k2 >= 0 else x['g'] <= BASE['g']
ITEMS = {}
for x in D_ITEMS['list']: ITEM_N.add(x['n'], x['i'])
for x in D_ITEMS['list']:
    if item_in_base(x):
        ITEM_N.add(x['n'], x['i'], prefer=x['n'] not in {ITEMS[j]['n'] for j in ITEMS})
        if 'tm' in x: continue
        y = {kk: x[kk] for kk in ('i', 'n', 'c', 'x', '$', 'f', 'e', 'l', 'fp', 'fe') if kk in x}
        y['g'] = min(x['g'], GEN)
        ITEMS[x['i']] = y
        for kk in y: WHY['item'][x['i']][kk] = SRC_NOW
        WHY['item'][x['i']]['in'] = f'in the base game ({BASE_N})'
h_items = entries('items')
for name, e in h_items.items():
    if e and e.get('new'):
        if ITEM_N.exact.get(name) in D_ITEM: err(path('items.json', name), f'"new": true, but the official games already have an item called "{name}". Take "new" out to change it, or pick another name.'); continue
        ITEM_N.add(name, custom_id('item', name), prefer=True)
for name, e in h_items.items():
    w = path('items.json', name)
    i = ITEM_N.get(name)
    if e is None:
        if i is None or i not in D_ITEM: err(w, f'null removes an item, but no official item is named "{name}".{did_you_mean(name, ITEM_N.exact)}')
        elif 'tm' in D_ITEM[i]: err(w, 'TMs and HMs are changed in machines.json, not here.')
        elif i not in ITEMS: warn(w, 'was not in the pack anyway.')
        else: del ITEMS[i]
        continue
    if e.get('new'):
        if i is None or i in D_ITEM: continue
        for r in ('category', 'description'):
            if r not in e: err(w, f'a new item needs "{r}".')
        ITEMS[i] = {'i': i, 'n': name, 'c': 0, 'g': GEN, 'x': -1}
        WHY['item'][i].update(i='ids.json', n='hack/items.json', **{'in': 'hack/items.json (new)'})
    else:
        if i is None: err(w, f'no item named "{name}".{did_you_mean(name, ITEM_N.exact)} For an item the official games do not have, add "new": true.'); continue
        if 'tm' in D_ITEM.get(i, {}): err(w, 'TMs and HMs are changed in machines.json, not here.'); continue
        if 'icon_of' in e: err(path(w, 'icon_of'), '"icon_of" is only for a new item ("new": true).')
        if i not in ITEMS:
            x = D_ITEM[i]
            ITEMS[i] = {kk: x[kk] for kk in ('i', 'n', 'c', 'x', '$', 'f', 'e', 'l', 'fp', 'fe') if kk in x}; ITEMS[i]['g'] = min(x['g'], GEN)
            for kk in ITEMS[i]: WHY['item'][i][kk] = SRC_NOW
            WHY['item'][i]['in'] = f'hack/items.json (not in {BASE_N})'
    y = ITEMS[i]
    if 'category' in e:
        if e['category'] not in CAT_ID: err(path(w, 'category'), f'no item category named "{e["category"]}".{did_you_mean(e["category"], CAT_ID)} Run: python3 scripts/build_pack.py --list categories')
        else: y['c'] = CAT_ID[e['category']]; WHY['item'][i]['c'] = 'hack/items.json'
    for f, kk in (('description', 'f'), ('effect', 'e')):
        if f in e:
            y[kk] = plain(e[f]); WHY['item'][i][kk] = 'hack/items.json'
            if kk == 'e' and 'l' in y and not e.get('new'): del y['l']
    if 'price' in e:
        if e['price'] is None: y.pop('$', None)
        else: y['$'] = e['price']
        WHY['item'][i]['$'] = 'hack/items.json'
    if e.get('new') and 'e' not in y and 'f' in y: y['e'] = y['f']
    if 'icon_of' in e:
        b = ITEM_N.need(e['icon_of'], path(w, 'icon_of'))
        if b in D_ITEM: y['x'] = D_ITEM[b].get('x', -1); WHY['item'][i]['x'] = f'hack/items.json: icon of {D_ITEM[b]["n"]}'
def item_ref(name, where):
    i = ITEM_N.need(name, where)
    if i is None: return None
    if i not in ITEMS and i in D_ITEM and 'tm' not in D_ITEM[i]:
        err(where, f'"{name}" is an official item but not one {BASE_N} has, so it is not in the pack. Add  "{D_ITEM[i]["n"]}": {{}}  to items.json to bring it in.'); return None
    return i

# ------------------------------------------------------------------ pokemon.json overrides
for name, e in h_poke.items():
    i = POKE_N.get(name)
    if i not in POKE: continue
    r, w, src = POKE[i], path('pokemon.json', name), 'hack/pokemon.json'
    sid = r['s']
    if 'types' in e:
        if len(set(e['types'])) != len(e['types']): err(path(w, 'types'), 'the same type twice. Give it once.')
        r['t'] = [TYPE_ID[t] for t in e['types']]; WHY['pokemon'][i]['t'] = src
    if 'stats' in e:
        for s, v in e['stats'].items():
            r['b'][STATS.index(s)] = v
            if v > 255: warn(path(w, 'stats', s), f'{v} is above 255, the highest a base stat can be in the games.')
        WHY['pokemon'][i]['b'] = src + (' (' + ', '.join(e['stats']) + ')' if len(e['stats']) < 6 and not r.get('new') else '')
    if 'abilities' in e or 'hidden_ability' in e:
        reg = [a for a in r['ab'] if not a[1]]; hid = [a for a in r['ab'] if a[1]]
        if 'abilities' in e:
            ids = [abil_ref(a, path(w, 'abilities', k)) for k, a in enumerate(e['abilities'])]
            if len(set(e['abilities'])) != len(e['abilities']): err(path(w, 'abilities'), 'the same ability twice. Give it once.')
            reg = [[a, 0] for a in ids if a is not None]
        if 'hidden_ability' in e:
            hid = []
            if e['hidden_ability'] is not None:
                a = abil_ref(e['hidden_ability'], path(w, 'hidden_ability'))
                if a is not None: hid = [[a, 1]]
        r['ab'] = reg + hid
        WHY['pokemon'][i]['ab'] = src + ('' if 'abilities' in e and 'hidden_ability' in e or r.get('new') else ' (hidden ability only)' if 'abilities' not in e else ' (ordinary abilities; hidden one inherited)')
    if 'held_items' in e:
        r['it'] = []
        for k, h in enumerate(e['held_items']):
            it = item_ref(h['item'], path(w, 'held_items', k, 'item'))
            if it is not None: r['it'].append([ITEMS[it]['n'] if it in ITEMS else h['item'], h['chance'], it])
        WHY['pokemon'][i]['it'] = src
    if 'ev_yield' in e: r['ev'] = [e['ev_yield'].get(s, 0) for s in STATS]; WHY['pokemon'][i]['ev'] = src
    if 'base_exp' in e: r['bx'] = e['base_exp']; WHY['pokemon'][i]['bx'] = src
    if 'height_m' in e: r['h'] = round(e['height_m'] * 10); WHY['pokemon'][i]['h'] = src
    if 'weight_kg' in e: r['w'] = round(e['weight_kg'] * 10); WHY['pokemon'][i]['w'] = src
    sp_fields = [f for f in SPECIES_F if f in e]
    if sp_fields and r.get('d') == 0:
        err(w, f'{", ".join(sp_fields)}: these belong to the whole species. Set them on "{default_of[sid]["n"]}" instead.'); continue
    s = SPECIES[sid]
    for f, kk, fn in (('catch_rate', 'cr', int), ('friendship', 'hp', int), ('egg_cycles', 'hc', int), ('growth', 'gw', str), ('genus', 'ge', plain),
                      ('legendary', 'lg', int), ('mythical', 'my', int), ('baby', 'bb', int)):
        if f in e: s[kk] = fn(e[f]); WHY['species'][sid][kk] = src
    if 'female_percent' in e:
        s['gr'] = -1 if e['female_percent'] is None else round(e['female_percent'] / 12.5); WHY['species'][sid]['gr'] = src
    if 'egg_groups' in e:
        s['eg'] = list(e['egg_groups']); s['eg_ids'] = sorted(EGG_ID[g] for g in e['egg_groups']); WHY['species'][sid]['eg'] = src
    if 'dex_text' in e: s['fl'] = {SVG: plain(e['dex_text'])}; WHY['species'][sid]['fl'] = src
    if r.get('new') and not r.get('d') == 0:
        for f in ('catch_rate', 'female_percent', 'egg_groups', 'growth'):
            if f not in e: warn(w, f'no "{f}" given for a new Pokémon; using {"45" if f == "catch_rate" else "50% female" if f == "female_percent" else "Undiscovered" if f == "egg_groups" else "medium"}.')
    if r.get('new') and 'height_m' not in e: warn(w, 'no "height_m" / "weight_kg" given; the page will show them blank.') if 'weight_kg' not in e else None

# ------------------------------------------------------------------ machines
def label_ok(lab): return re.fullmatch(r'(TM|HM|TR)\d{1,3}', lab)
MACH = collections.OrderedDict()   # label -> move id
mach_why, mach_item = {}, {}
h_mach = HACK['machines']
if not h_mach.get('$replace'):
    for x in D_ITEMS['list']:
        if 'tm' in x:
            mv = next((t[0] for t in x['tm'] if BASE['i'] in t[1:]), None)
            if mv is not None and mv not in removed_moves: MACH[x['n']] = use_move(mv); mach_why[x['n']] = f'base game ({BASE_N})'
for x in D_ITEMS['list']:
    if 'tm' in x: mach_item.setdefault(x['n'], x)
mach_learners = {}
for lab, e in entries('machines').items():
    w = path('machines.json', lab)
    if not label_ok(lab): err(w, f'"{lab}" is not a machine label. Labels look like TM05, TM112, HM03.'); continue
    if e is None:
        if lab not in MACH: warn(w, 'null removes a machine, but the pack has no such machine.')
        MACH.pop(lab, None); continue
    mname = e if isinstance(e, str) else e['move']
    mv = move_ref(mname, w if isinstance(e, str) else path(w, 'move'))
    if mv is None: continue
    MACH[lab] = mv; mach_why[lab] = 'hack/machines.json'
    if isinstance(e, dict) and 'learners' in e: mach_learners[lab] = e['learners']
by_move = collections.defaultdict(list)
for lab, mv in MACH.items(): by_move[mv].append(lab)
for mv, labs in by_move.items():
    if len(labs) > 1:
        src = [l for l in labs if mach_why[l].startswith('hack')] or labs
        err(path('machines.json', src[-1]), f'{MOVES[mv]["n"]} is taught by {" and ".join(labs)}. A move can be on one machine only: change one of them' +
            (f', or remove the inherited one with  "{[l for l in labs if l not in src][0]}": null' if len(src) < len(labs) else '') + '.')
MACH_OF = {mv: labs[0] for mv, labs in by_move.items()}
def mach_sort(lab): return (lab[:2] != 'TM', lab[:2], int(lab[2:]))

# ------------------------------------------------------------------ learnsets
def game_list(i):
    """The move list a Pokémon inherits: the base game's; if it is not in the base game, the earliest later
    game that has it; failing that, the latest earlier one."""
    mv = D_P.get(i, {}).get('mv', {})
    if str(BASE['i']) in mv: return mv[str(BASE['i'])], BASE
    have = sorted((D_VG[int(k2)] for k2 in mv if int(k2) in D_VG), key=lambda v: v['o'])
    later = [v for v in have if v['o'] > BASE['o']]
    pick = later[0] if later else have[-1] if have else None
    return (mv[str(pick['i'])], pick) if pick else ([], None)
LEARN = {}   # pid -> {'level': [[lv, move]], 'machine': [move], 'tutor': [move], 'egg': [move]}
learn_why = collections.defaultdict(dict)
dropped_machine = collections.Counter()
for i, r in POKE.items():
    L = {'level': [], 'machine': [], 'tutor': [], 'egg': []}
    if not r.get('new'):
        rows, game = game_list(i)
        src = f'base game ({BASE_N})' if game is BASE else f'{game["n"]} ({r["n"]} is not in {BASE_N})' if game else 'none: no official game lists moves for it'
        for row in rows:
            mv, meth, lv = row[0], row[1], row[2]
            if mv in removed_moves or mv not in D_MOVE: continue
            if meth == 1: L['level'].append([lv, use_move(mv)])
            elif meth == 2: L['egg'].append(use_move(mv))
            elif meth == 3: L['tutor'].append(use_move(mv))
            elif meth == 4:
                if mv in MACH_OF: L['machine'].append(mv)
                else: dropped_machine[i] += 1
        for m in L: learn_why[i][m] = src
        if dropped_machine[i]: learn_why[i]['machine'] += f'; {dropped_machine[i]} left out because the move is not on a machine in this pack'
    else:
        for m in L: learn_why[i][m] = 'none (new Pokémon)'
    LEARN[i] = L
for lab, who in mach_learners.items():
    mv, w = MACH[lab], path('machines.json', lab, 'learners')
    if who == 'official':
        n = 0
        for i in POKE:
            if any(row[0] == mv and row[1] in (3, 4) for rows in D_P.get(i, {}).get('mv', {}).values() for row in rows) and mv not in LEARN[i]['machine']:
                LEARN[i]['machine'].append(mv); n += 1
                learn_why[i]['machine'] += f'; + {MOVES[mv]["n"]} (machines.json › {lab}: learns it by machine or tutor in an official game)'
        if not n: warn(w, f'"official": no Pokémon in the roster learns {MOVES[mv]["n"]} by machine or tutor in any official game.')
    else:
        for k, name in enumerate(who):
            i = POKE_N.need(name, path(w, k))
            if i is not None and i not in POKE: err(path(w, k), f'"{name}" is not in this pack\'s roster.')
            elif i is not None and mv not in LEARN[i]['machine']:
                LEARN[i]['machine'].append(mv); learn_why[i]['machine'] += f'; + {MOVES[mv]["n"]} (machines.json › {lab})'
h_learn = entries('learnsets')
order = sorted(h_learn, key=lambda n: 'copy' in h_learn[n])  # plain entries first, so a copy sees finished lists
for name in order:
    e, w = h_learn[name], path('learnsets.json', name)
    i = POKE_N.need(name, w)
    if i is None: continue
    if i not in POKE: err(w, f'"{name}" is not in this pack\'s roster.'); continue
    if 'copy' in e:
        b = POKE_N.need(e['copy'], path(w, 'copy'))
        if b is not None and b not in POKE: err(path(w, 'copy'), f'"{e["copy"]}" is not in this pack\'s roster.')
        elif b is not None and 'copy' in h_learn.get(POKE[b]['n'], {}): err(path(w, 'copy'), f'"{e["copy"]}" is itself a copy. Copy from the Pokémon it copies.')
        elif b is not None:
            LEARN[i] = {m: [list(x) if isinstance(x, list) else x for x in v] for m, v in LEARN[b].items()}
            for m in LEARN[i]: learn_why[i][m] = f'hack/learnsets.json: copy of {POKE[b]["n"]}'
    for meth in METHODS:
        if meth not in e: continue
        spec, mw = e[meth], path(w, meth)
        add = spec if isinstance(spec, list) else spec.get('add', [])
        rem = [] if isinstance(spec, list) else spec.get('remove', [])
        cur = [] if isinstance(spec, list) else LEARN[i][meth]
        for k, mname in enumerate(rem):
            mv = MOVE_N.need(mname, path(mw, 'remove', k))
            if mv is None: continue
            keep = [x for x in cur if (x[1] if meth == 'level' else x) != mv]
            if len(keep) == len(cur): warn(path(mw, 'remove', k), f'{name} did not have {mname} in its {meth} list.')
            cur = keep
        for k, x in enumerate(add):
            aw = path(mw, k) if isinstance(spec, list) else path(mw, 'add', k)
            mv = move_ref(x[1] if meth == 'level' else x, aw)
            if mv is None: continue
            if meth == 'level':
                if [x[0], mv] in cur: warn(aw, f'{MOVES[mv]["n"]} at level {x[0]} is listed twice.'); continue
                cur.append([x[0], mv])
            else:
                if meth == 'machine' and mv not in MACH_OF:
                    err(aw, f'{MOVES[mv]["n"]} is not on a TM or HM in this pack. Put it on one in machines.json, or list it under "tutor".'); continue
                if mv in cur: warn(aw, f'{MOVES[mv]["n"]} is listed twice.'); continue
                cur.append(mv)
        LEARN[i][meth] = cur
        learn_why[i][meth] = 'hack/learnsets.json (whole list)' if isinstance(spec, list) else learn_why[i][meth] + f'; hack/learnsets.json: +{len(add)} −{len(rem)}'
for lab, mv in MACH.items():
    if mach_why[lab].startswith('hack') and not any(mv in L['machine'] for L in LEARN.values()):
        warn(path('machines.json', lab), f'no Pokémon learns {MOVES[mv]["n"]} from it. Name them with "learners" here, or under "machine" in learnsets.json.')
for i, L in LEARN.items():
    if not any(L.values()): warn(path('learnsets.json', POKE[i]['n']), 'this Pokémon has no moves at all.' + (' A new Pokémon needs an entry in learnsets.json.' if POKE[i].get('new') else ''))

# ------------------------------------------------------------------ evolutions
PARENT = {}   # species -> (parent species, how)
evo_why = {}
def walk(n, parent):
    s = n['s']
    here = s in SPECIES
    if here and parent is not None and s not in PARENT:
        PARENT[s] = (parent, n.get('c', 'Special')); evo_why[s] = SRC_NOW
    for kid in n.get('e', []): walk(kid, s if here else parent)
for n in D_CHAINS.values(): walk(n, None)
def species_ref(name, where):
    i = POKE_N.need(name, where)
    if i is None: return None
    if i not in POKE: err(where, f'"{name}" is not in this pack\'s roster.'); return None
    if POKE[i].get('d') == 0:
        err(where, f'"{name}" is a form. Evolutions are between species here: use "{default_of[POKE[i]["s"]]["n"]}" and say the form in "how", e.g. "… (into {name})".'); return None
    return POKE[i]['s']
for name, e in entries('evolutions').items():
    w = path('evolutions.json', name)
    s = species_ref(name, w)
    if s is None: continue
    if e is None:
        if s not in PARENT: warn(w, f'{name} did not evolve from anything.')
        PARENT.pop(s, None); evo_why[s] = 'hack/evolutions.json (removed)'; continue
    p = species_ref(e['from'], path(w, 'from'))
    if p is None: continue
    if p == s: err(w, 'a Pokémon cannot evolve from itself.'); continue
    PARENT[s] = (p, plain(e['how'])); evo_why[s] = 'hack/evolutions.json'
for s in list(PARENT):   # no loops
    seen, x = {s}, PARENT[s][0]
    while x in PARENT:
        if x in seen:
            err(path('evolutions.json', default_of[s]['n']), 'this makes a loop: ' + ' → '.join(default_of[y]['n'] for y in list(seen)) + '.'); del PARENT[s]; break
        seen.add(x); x = PARENT[x][0]
kids = collections.defaultdict(list)
for s in sorted(PARENT, key=lambda s: (list(POKE).index(default_of[s]['i']))): kids[PARENT[s][0]].append(s)
CHAINS, chain_of, used = {}, {}, set()
def node(s, key):
    chain_of[s] = key
    n = {'s': s}
    if s in PARENT: n['c'] = PARENT[s][1]
    if kids.get(s): n['e'] = [node(k2, key) for k2 in kids[s]]
    return n
for s in sorted(SPECIES):
    if s in PARENT: continue
    key = D_S[s]['ch'] if s in D_S and D_S[s].get('ch') and D_S[s]['ch'] not in used else 100000 + s
    used.add(key); CHAINS[key] = node(s, key)

# ------------------------------------------------------------------ encounters
ENC = collections.defaultdict(dict)   # pid -> {(place, method): [min, max, rate]}
enc_why = {}
h_enc = HACK['encounters']
places_base = set()
if not h_enc.get('$replace'):
    vnames = {v: D_META['vers'][str(v)]['n'] for v in BASE['v']}
    for i in POKE:
        per = {v: {(r[0], r[1]): r[2:] for r in D_P.get(i, {}).get('en', {}).get(str(v), [])} for v in BASE['v']}
        keys = []
        for v in BASE['v']: keys += [k2 for k2 in per[v] if k2 not in keys]
        for k2 in keys:
            have = [v for v in BASE['v'] if k2 in per[v]]
            vals = [per[v][k2] for v in have]
            meth = k2[1] if len(have) == len(BASE['v']) else f'{k2[1]} · {" / ".join(vnames[v] for v in have)} only'
            ENC[i][(k2[0], meth)] = [min(x[0] for x in vals), max(x[1] for x in vals), max(x[2] for x in vals)]
            places_base.add(k2[0])
    for p in places_base: enc_why[p] = f'base game ({BASE_N})'
for place, methods in entries('encounters').items():
    w = path('encounters.json', place)
    for i in ENC:   # a place in the file replaces that place
        for k2 in [k2 for k2 in ENC[i] if k2[0] == place]: del ENC[i][k2]
    if methods is None:
        if place not in places_base: warn(w, 'null removes a place, but the pack has no such place.' + did_you_mean(place, places_base))
        enc_why.pop(place, None); continue
    enc_why[place] = 'hack/encounters.json'
    for meth, rows in methods.items():
        total, any_rate = 0, False
        for k, row in enumerate(rows):
            i = POKE_N.need(row['pokemon'], path(w, meth, k, 'pokemon'))
            if i is None: continue
            if i not in POKE: err(path(w, meth, k, 'pokemon'), f'"{row["pokemon"]}" is not in this pack\'s roster. Add it to pack.json › roster › include.'); continue
            lv = row.get('levels')
            lo, hi = (lv, lv) if isinstance(lv, int) else (lv[0], lv[1]) if lv else (0, 0)
            if lo > hi: err(path(w, meth, k, 'levels'), f'[{lo}, {hi}]: the lower level comes first.'); continue
            if not lv: warn(path(w, meth, k), 'no "levels" given; the page will show level 0.')
            rate = row.get('rate', 0)
            any_rate = any_rate or 'rate' in row; total += rate
            cur = ENC[i].get((plain(place), plain(meth)))
            if cur: cur[0] = min(cur[0], lo); cur[1] = max(cur[1], hi); cur[2] = cur[2] + rate
            else: ENC[i][(plain(place), plain(meth))] = [lo, hi, rate]
        if any_rate and not re.search(r'gift|trade|static|event', meth, re.I) and abs(total - 100) > 1.5:
            warn(path(w, meth), f'the rates add up to {total:g}%, not 100%.')
for i in ENC:
    for k2, v in ENC[i].items(): v[2] = int(round(min(v[2], 100)))

# held items inherited from the base game (the higher chance where its versions differ)
held_by = collections.defaultdict(dict)
for i, r in POKE.items():
    if 'it' not in r:
        best = {}
        for v in BASE['v']:
            for row in D_P.get(i, {}).get('it', {}).get(str(v), []):
                if len(row) > 2 and row[2] in ITEMS and row[1] > best.get(row[2], 0): best[row[2]] = row[1]
        r['it'] = [[ITEMS[it]['n'], pct, it] for it, pct in sorted(best.items())]
        WHY['pokemon'][i]['it'] = f'base game ({BASE_N})' if not r.get('new') else 'none (new Pokémon)'
    for nme, pct, it in r['it']: held_by[it][i] = pct
stop_on_errors()

# ------------------------------------------------------------------ --show
def explain(q):
    hits = []
    for kind, N, table in (('Pokémon', POKE_N, POKE), ('move', MOVE_N, MOVES), ('ability', ABIL_N, ABILS), ('item', ITEM_N, ITEMS)):
        i = N.get(q)
        if i is not None and (i in table or (kind == 'move' and i in removed_moves)): hits.append((kind, i))
    lab = next((l for l in MACH if nk(l) == nk(q)), None)
    if not hits and not lab:
        allnames = list(POKE_N.exact) + list(MOVE_N.exact) + list(ABIL_N.exact) + list(ITEM_N.exact) + list(MACH)
        print(f'Nothing in the pack is named "{q}".{did_you_mean(q, allnames)}'); return
    def line(k2, v, why): print(f'  {k2:<16}{v}\n  {"":<16}← {why}')
    if lab:
        print(f'{lab}  (machine)'); line('move', MOVES[MACH[lab]]['n'], mach_why[lab])
        line('learned by', f'{sum(1 for L in LEARN.values() if MACH[lab] in L["machine"])} Pokémon', 'see each Pokémon'); print()
    for kind, i in hits:
        if kind == 'Pokémon':
            r, s, W, WS = POKE[i], SPECIES[POKE[i]['s']], WHY['pokemon'][i], WHY['species'][POKE[i]['s']]
            print(f'{r["n"]}  (Pokémon, id {i}, species {r["s"]}' + (', form' if r.get('d') == 0 else '') + ')')
            line('in the pack', 'yes', why_in.get(i, ''))
            line('types', ' / '.join(TYPE_NAME[t] for t in r['t']), W.get('t', 'hack/pokemon.json'))
            line('stats', '  '.join(f'{a} {b}' for a, b in zip(('HP', 'Atk', 'Def', 'SpA', 'SpD', 'Spe'), r['b'])) + f'  (total {sum(r["b"])})', W.get('b', 'hack/pokemon.json'))
            line('abilities', ', '.join(ABILS[a]['n'] + (' (hidden)' if h else '') for a, h in r['ab']) or 'none', W.get('ab', 'hack/pokemon.json'))
            line('held items', ', '.join(f'{n} {p}%' for n, p, _ in r['it']) or 'none', W.get('it', ''))
            line('EV yield', ', '.join(f'{v} {a}' for a, v in zip(('HP', 'Atk', 'Def', 'SpA', 'SpD', 'Spe'), r['ev']) if v) or 'none', W.get('ev', 'default for a new Pokémon'))
            if r.get('d') != 0:
                line('catch rate', s['cr'], WS['cr']); line('gender', 'genderless' if s['gr'] is not None and s['gr'] < 0 else f'{(s["gr"] or 0) * 12.5:g}% female', WS['gr'])
                line('egg groups', ', '.join(s['eg']) or 'none', WS['eg']); line('growth', s['gw'], WS['gw'])
                line('Pokédex text', (s['fl'].get(SVG, '')[:70] + ('…' if len(s['fl'].get(SVG, '')) > 70 else '')) or 'none', WS['fl'])
            sid = r['s']
            if sid in PARENT: line('evolves from', f'{default_of[PARENT[sid][0]]["n"]}: {PARENT[sid][1]}', evo_why.get(sid, ''))
            for k2 in kids.get(sid, []): line('evolves into', f'{default_of[k2]["n"]}: {PARENT[k2][1]}', evo_why.get(k2, ''))
            L = LEARN[i]
            line('level-up moves', ', '.join(f'{MOVES[m]["n"]} ({lv if lv else "evo"})' for lv, m in sorted(L['level'], key=lambda x: x[0])) or 'none', learn_why[i]['level'])
            line('machines', ', '.join(f'{MACH_OF[m]} {MOVES[m]["n"]}' for m in sorted(L['machine'], key=lambda m: mach_sort(MACH_OF[m]))) or 'none', learn_why[i]['machine'])
            line('tutor moves', ', '.join(sorted(MOVES[m]['n'] for m in L['tutor'])) or 'none', learn_why[i]['tutor'])
            line('egg moves', ', '.join(sorted(MOVES[m]['n'] for m in L['egg'])) or 'none', learn_why[i]['egg'])
            for (pl, me), v in sorted(ENC.get(i, {}).items()): line('found', f'{pl}, {me}, Lv {v[0]}' + (f'–{v[1]}' if v[1] != v[0] else '') + (f', {v[2]}%' if v[2] else ''), enc_why.get(pl, ''))
            if not ENC.get(i): line('found', 'nowhere', 'no encounter lists it')
        elif kind == 'move':
            if i in removed_moves: print(f'{D_MOVE[i]["n"]}  (move)\n  not in the pack\n  {"":<16}← hack/moves.json (null)\n'); continue
            m, W = MOVES[i], WHY['move'][i]
            print(f'{m["n"]}  (move, id {i})')
            line('type', TYPE_NAME[m['t']], W['t']); line('category', {1: 'status', 2: 'physical', 3: 'special'}[m['c']], W['c'])
            line('power', m['p'] if m['p'] is not None else '—', W['p']); line('accuracy', m['a'] if m['a'] is not None else '—', W['a']); line('PP', m['pp'], W['pp'])
            line('priority', m['pr'], W['pr']); line('effect chance', m['ec'] if m.get('ec') else '—', W['ec']); line('target', m.get('tg', ''), W['tg'])
            line('effect', m.get('e', ''), W['e']); line('description', m.get('f', ''), W['f'])
            line('flags', ', '.join(f for k2, f in enumerate(FLAGS) if m.get('fl', 0) >> k2 & 1) or 'none', W.get('fl', W['t'] if i in D_MOVE else 'default for a new move'))
            if i in MACH_OF: line('machine', MACH_OF[i], mach_why[MACH_OF[i]])
            line('learned by', f'{sum(1 for L in LEARN.values() if i in L["machine"] or i in L["tutor"] or i in L["egg"] or any(x[1] == i for x in L["level"]))} Pokémon', 'see each Pokémon')
        elif kind == 'ability':
            a, W = ABILS[i], WHY['ability'][i]
            print(f'{a["n"]}  (ability, id {i})')
            line('effect', a['e'], W['e']); line('details', a['l'] or '—', W['l']); line('description', a['f'], W['f'])
            line('had by', ', '.join(r['n'] for r in POKE.values() if any(x[0] == i for x in r['ab']))[:300] or 'no Pokémon', 'see each Pokémon')
        else:
            y, W = ITEMS[i], WHY['item'][i]
            print(f'{y["n"]}  (item, id {i})')
            line('in the pack', 'yes', W.get('in', ''))
            line('category', D_ITEMS['cat'][str(y['c'])][0] if str(y['c']) in D_ITEMS['cat'] else '?', W.get('c', '')); line('price', y.get('$', '—'), W.get('$', W.get('c', '')))
            line('description', y.get('f', ''), W.get('f', '')); line('effect', y.get('e', ''), W.get('e', ''))
            line('held by', ', '.join(f'{POKE[p]["n"]} {c}%' for p, c in sorted(held_by.get(i, {}).items())) or 'no Pokémon', 'see each Pokémon')
        print()
if args.show:
    for q in args.show: explain(q)
    for w in WARNINGS: print('(warning) ' + w)
    sys.exit(0)

# ------------------------------------------------------------------ emit
index, row_of = [], {}
for i, r in POKE.items():
    e = {'i': i, 's': r['s'], 'n': r['n'], 't': r['t'], 'g': r['g'], 'b': r['b'], 'a': [-a if h else a for a, h in r['ab']], 'x': r['x']}
    for kk in ('f', 'd', 'j'):
        if kk in r: e[kk] = r[kk]
    row_of[i] = len(index); index.append(e)
SH = D_META.get('shard', 16)
shards = collections.defaultdict(lambda: {'p': {}, 's': {}})
learn = collections.defaultdict(dict)
for sid, rs in sorted(by_species.items()):
    s = dict(SPECIES[sid]); s.pop('eg_ids', None)
    s['fm'] = [r['i'] for r in rs]; s['ch'] = chain_of[sid]
    shards[(sid - 1) // SH]['s'][str(sid)] = s
    for r in rs:
        i, L = r['i'], LEARN[r['i']]
        rows = [[m, 1, lv] for lv, m in L['level']] + [[m, 2, 0] for m in L['egg']] + [[m, 3, 0] for m in L['tutor']] + [[m, 4, 0, MACH_OF[m]] for m in L['machine'] if m in MACH_OF]
        rows = [x for x in rows if x[0] in MOVES]
        rows.sort(key=lambda x: (x[1], x[2], mach_sort(x[3]) if len(x) > 3 else (), MOVES[x[0]]['n']))
        for x in rows: learn[x[0]][i] = learn[x[0]].get(i, 0) | 1 << (x[1] - 1)
        en = sorted([pl, me, *v] for (pl, me), v in ENC.get(i, {}).items())
        shards[(sid - 1) // SH]['p'][str(i)] = {'h': r['h'], 'w': r['w'], 'bx': r['bx'], 'ev': r['ev'], 'ab': r['ab'], 'mv': {SVG: rows},
                                               'en': {SVG: en} if en else {}, 'it': {SVG: r['it']} if r['it'] else {}}
used_abil = {a for r in POKE.values() for a, _ in r['ab']}
abil_out = [ABILS[i] for i in sorted(ABILS)]
moves_out = [MOVES[i] for i in sorted(MOVES)]
def gap_runs(nums):
    out, prev, s, k2 = [], -1, sorted(nums), 0
    while k2 < len(s):
        j = k2
        while j + 1 < len(s) and s[j + 1] == s[j] + 1: j += 1
        out += [s[k2] - prev - 1, j - k2]; prev, k2 = s[j], j + 1
    return out
lfile = {}
for m in sorted(learn):
    by_bits = collections.defaultdict(list)
    for i, bits in learn[m].items(): by_bits[bits].append(row_of[i])
    lfile[str(m)] = [x for bits, rs in sorted(by_bits.items()) for x in (bits, gap_runs(rs))]
items_out = []
for lab in sorted(MACH, key=mach_sort):
    d = mach_item.get(lab)
    proto = mach_item.get('TM01', {})
    items_out.append({'i': d['i'] if d else custom_id('item', lab), 'n': lab, 'c': (d or proto).get('c', CAT_ID.get('Machines', 37)), 'g': min((d or {}).get('g', GEN), GEN),
                      'x': (d or proto).get('x', -1), 'tm': [[MACH[lab], VG]]})
evo_items = collections.defaultdict(list)
for s, (p, how) in PARENT.items():
    for y in ITEMS.values():
        if len(y['n']) > 3 and re.search(r'(?<![A-Za-zé])' + re.escape(y['n']) + r'(?![A-Za-zé])', how) and [p, s] not in evo_items[y['i']]: evo_items[y['i']].append([p, s])
for i in sorted(ITEMS):
    y = dict(ITEMS[i])
    if i in held_by: y['h'] = {SVG: sorted([p, c] for p, c in held_by[i].items())}
    if i in evo_items: y['ev'] = evo_items[i]
    items_out.append(y)
items_out.sort(key=lambda y: y['i'])
cats = {str(y['c']) for y in items_out}
built = args.built or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
if not re.fullmatch(r'\d{4}-\d\d-\d\d', built): sys.exit('--built must be YYYY-MM-DD')
dx_names = sorted({d[0] for s in SPECIES.values() for d in s['dx']})
meta = {'types': D_META['types'], 'vgs': [{'i': VG, 'n': PACK['name'], 'g': GEN, 'o': 1, 'v': [VG]}], 'vers': {SVG: {'n': PACK['short'], 'vg': VG}},
        'methods': D_META['methods'], 'eff': {a: {d: next((f for x, y, f, g in sorted(D_META.get('effp', []), key=lambda r: r[3]) if str(x) == a and str(y) == d and g >= GEN), v)
                                                  for d, v in row.items()} for a, row in D_META['eff'].items()},
        'effp': [], 'src': {'built': built, 'pack': PID_, 'base': base_slug, 'dexter': D_META.get('src', {})}, 'dx': {SVG: dx_names} if dx_names else {},
        'nat': D_META['nat'], 'abil': abil_out, 'exp': D_META['exp'], 'shard': SH, 'per': D_META.get('per', 100), 'lg': [VG]}
sp = set(SPECIES)
gifts = [i for i, d in ENC.items() if d and all(re.search(r'gift|trade', k2[1], re.I) for k2 in d)]
avail = {'wild': {SVG: runs(i for i, d in ENC.items() if d)}, 'gift': {SVG: runs(gifts)}, 'in': {SVG: runs(POKE)},
         'lg': runs(s for s in sp if SPECIES[s]['lg']), 'my': runs(s for s in sp if SPECIES[s]['my']), 'bb': runs(s for s in sp if SPECIES[s]['bb'])}
files = collections.OrderedDict()
files['index.json'] = index
files['meta.json'] = meta
files['moves.json'] = moves_out
files['chains.json'] = {str(k2): v for k2, v in sorted(CHAINS.items())}
files['avail.json'] = avail
files['hm.json'] = {SVG: [[int(lab[2:]), mv] for lab, mv in sorted(MACH.items(), key=lambda x: mach_sort(x[0])) if lab.startswith('HM')]}
files['breed.json'] = {'g': D_BREED['g'], 's': {str(s): [SPECIES[s]['eg_ids'], SPECIES[s]['gr'] if SPECIES[s]['gr'] is not None else -1] for s in sorted(sp)}}
files['learn.json'] = {str(m): [[i, 1 << (GEN - 1)] for i in sorted(d)] for m, d in sorted(learn.items())}
files[f'l{VG}.json'] = lfile
# ---- NPCs (hack/npcs.json): tutors, trades, gifts, shops, people who give items, items found at a place.
# Not inherited: the base game's NPCs are not in a pack, since a hack moves them. Each entry has its own id (1-999),
# never reused, because the app's link to it is the game's id × 1000 + that id.
npcs_out, npc_ids = [], {}
TM_ITEM = {x['n']: x['i'] for x in D_ITEMS['list'] if 'tm' in x}  # machines are items too: "TM05"
def poke_ref(name, where):
    i = POKE_N.need(name, where)
    if i is not None and i not in POKE: err(where, f'"{name}" is not in this pack\'s roster.'); return None
    return i
def npc_item(name, where): return TM_ITEM[name] if name in TM_ITEM else item_ref(name, where)
for key, t in entries('npcs').items():
    w = path('npcs.json', key)
    if t['id'] in npc_ids: err(path(w, 'id'), f'{t["id"]} is already the id of "{npc_ids[t["id"]]}". Give each entry its own, and never reuse one.'); continue
    npc_ids[t['id']] = key
    kind = {'tutor': 't', 'trade': 'x', 'gift': 'g', 'shop': 's', 'item': 'i', 'found': 'f'}[t['kind']]
    o = {'i': VG * 1000 + t['id'], 'g': VG, 'k': kind, 'pl': plain(t['place'])}
    for a_, b_ in (('spot', 'sp'), ('name', 'nm'), ('who', 'who'), ('need', 'need'), ('note', 'note'), ('level', 'lv'), ('nick', 'nick'), ('wants_text', 'wt'), ('price', '$'), ('currency', 'cur')):
        if t.get(a_): o[b_] = plain(t[a_]) if isinstance(t[a_], str) else t[a_]
    if t.get('egg'): o['egg'] = 1
    need = {'t': 'moves', 'x': 'gives', 'g': 'gives', 's': 'items', 'i': 'items', 'f': 'items'}[kind]
    if not t.get(need): err(w, f'a {t["kind"]} needs "{need}".'); continue
    ok = True
    if kind == 't':
        if t.get('pay'): o['pay'] = npc_item(t['pay'], path(w, 'pay'))
        o['m'] = [[move_ref(m, path(w, 'moves', m)), c] for m, c in t['moves'].items()]
        ok = all(x[0] is not None for x in o['m']) and o.get('pay', 0) is not None
    elif kind in 'sif':
        o['it'] = [[npc_item(n_, path(w, 'items', n_)), *(c if isinstance(c, list) else [c] if kind == 's' else [0, plain(c)] if c else [0])] for n_, c in t['items'].items()]
        ok = all(x[0] is not None for x in o['it'])
    else:
        o['p'] = [poke_ref(x, path(w, 'gives')) for x in t['gives']]
        if t.get('wants'): o['w'] = [poke_ref(x, path(w, 'wants')) for x in t['wants']]
        if t.get('item'): o['it'] = npc_item(t['item'], path(w, 'item'))
        ok = None not in o['p'] + o.get('w', []) and o.get('it', 0) is not None
    if ok: npcs_out.append(o)
if npcs_out: files['npcs.json'] = sorted(npcs_out, key=lambda o: o['i'])
files['items.json'] = {'per': D_ITEMS.get('per', 400), 'vgs': [], 'pk': D_ITEMS['pk'], 'cat': {k2: v for k2, v in D_ITEMS['cat'].items() if k2 in cats}, 'list': items_out}
if PACK.get('calc'):
    files['sd.json'] = {str(i): D_SD[str(i)] for i in POKE if str(i) in D_SD}
for sh, d in sorted(shards.items()): files[f'p{sh}.json'] = d
dsrc = D_META.get('src', {})
credits = [{k2: plain(c[k2]) for k2 in ('what', 'who', 'url', 'terms')} for c in PACK['credits']] + [
    {'what': 'Everything the hack files do not change: ids and names, the base game\'s data, sprite and icon slots, effect summaries, type chart, natures',
     'who': 'PokéAPI and Pokémon Showdown, by way of Dexter', 'url': 'https://github.com/dexter-db/dexter-db.github.io',
     'terms': 'PokéAPI data: BSD 3-Clause, © 2013–2023 Paul Hallett and PokéAPI contributors. Pokémon Showdown: MIT, © 2011–2026 Guangcong Luo and other contributors. Dexter build: '
              + ', '.join(f'{k2} {str(v)[:10]}' for k2, v in sorted(dsrc.items()))},
    {'what': 'Pokémon', 'who': 'Nintendo, Creatures Inc., GAME FREAK inc.', 'url': '',
     'terms': 'Pokémon and all related names are trademarks of their owners. Unofficial, non-commercial fan work; not endorsed by them or by the hack\'s makers.'}]
pack = collections.OrderedDict([('dexpack', 1), ('id', PID_), ('name', plain(PACK['name'])), ('short', plain(PACK['short'])), ('version', plain(PACK['version'])),
                                ('built', built), ('vg', VG), ('gen', GEN), ('calc', bool(PACK.get('calc'))), *([('mech', PACK['mech'])] if isinstance(PACK.get('mech'), list) else []), ('catch', PACK['catch'] if isinstance(PACK.get('catch'), str) else bool(PACK.get('catch'))),
                                ('credits', credits), ('files', files)])
def clean(v):
    """Text in a pack is plain: the app shows it as written, so no angle brackets (inherited text has a few)."""
    if isinstance(v, str): return v.replace('<', '‹').replace('>', '›')
    if isinstance(v, list): return [clean(x) for x in v]
    if isinstance(v, dict): return {k2: clean(x) for k2, x in v.items()}
    return v
for name in list(files): files[name] = clean(files[name])
os.makedirs(args.out, exist_ok=True)
raw = json.dumps(pack, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
out_path = os.path.join(args.out, f'{PID_}.dexpack')
with open(out_path, 'wb') as fh:
    with gzip.GzipFile(filename='', mode='wb', fileobj=fh, compresslevel=9, mtime=0) as gz: gz.write(raw)
if args.unpacked:
    ud = os.path.join(args.out, PID_); os.makedirs(ud, exist_ok=True)
    for old in os.listdir(ud): os.remove(os.path.join(ud, old))
    for name, val in files.items():
        with open(os.path.join(ud, name), 'w', encoding='utf-8') as fh: json.dump(val, fh, separators=(',', ':'), ensure_ascii=False)
if IDS != ids_before:
    with open(IDS_PATH, 'w', encoding='utf-8') as fh: json.dump(IDS, fh, indent=1, ensure_ascii=False); fh.write('\n')

# ------------------------------------------------------------------ summary (also saved for the page)
def changed(kind, table, src_prefix='hack/'):
    return sum(1 for i in table if any(str(v).startswith(src_prefix) for v in WHY[kind][i].values()))
n_new = {'pokemon': len(new_poke), 'moves': sum(1 for i in MOVES if i >= CUSTOM_FROM), 'abilities': sum(1 for i in ABILS if i >= CUSTOM_FROM),
         'items': sum(1 for i in ITEMS if i >= CUSTOM_FROM)}
places = sorted({k2[0] for d in ENC.values() for k2 in d})
summary = collections.OrderedDict([
    ('id', PID_), ('name', pack['name']), ('version', pack['version']), ('built', built), ('base', BASE_N), ('gen', GEN), ('bytes', os.path.getsize(out_path)),
    ('pokemon', len(index)), ('species', len(SPECIES)), ('forms', sum(1 for e in index if e.get('d') == 0)), ('pokemon_new', n_new['pokemon']),
    ('pokemon_changed', sum(1 for n in h_poke if not h_poke[n].get('new'))),
    ('moves', len(moves_out)), ('moves_new', n_new['moves']), ('moves_changed', sum(1 for n, e in h_moves.items() if e and not e.get('new'))), ('moves_removed', len(removed_moves)),
    ('abilities', len(abil_out)), ('abilities_new', n_new['abilities']), ('abilities_changed', sum(1 for e in h_abils.values() if not e.get('new'))),
    ('machines', len(MACH)), ('tms', sum(1 for l in MACH if not l.startswith('HM'))), ('hms', sum(1 for l in MACH if l.startswith('HM'))),
    ('machines_changed', sum(1 for l in MACH if mach_why[l].startswith('hack'))),
    ('learnsets_changed', len(h_learn)), ('evolutions', len(PARENT)), ('evolutions_changed', sum(1 for v in evo_why.values() if v.startswith('hack'))),
    ('places', len(places)), ('places_hack', sum(1 for p in places if enc_why.get(p, '').startswith('hack'))), ('encounter_rows', sum(len(d) for d in ENC.values())),
    ('pokemon_found', sum(1 for d in ENC.values() if d)), ('items', len(items_out)), ('items_new', n_new['items']),
    ('items_changed', sum(1 for n, e in h_items.items() if e and not e.get('new'))), ('warnings', len(WARNINGS))])
with open(os.path.join(args.out, f'{PID_}.summary.json'), 'w', encoding='utf-8') as fh: json.dump(summary, fh, indent=1, ensure_ascii=False); fh.write('\n')
S_ = summary
print(f'{pack["name"]} {pack["version"]}  →  {os.path.relpath(out_path)}  ({S_["bytes"]:,} bytes, {len(files)} files, built {built})')
print(f'  base game {BASE_N}; values as of Gen {GEN} ({RULES_N}); Dexter data built {dsrc.get("built", "?")}')
print(f'  {"":14}{"in pack":>8}{"inherited":>11}{"changed":>9}{"new":>6}')
def row(label, total, ch, new, extra=''):
    print(f'  {label:<14}{total:>8,}{total - ch - new:>11,}{ch:>9,}{new:>6,}{extra}')
row('Pokémon', S_['pokemon'], S_['pokemon_changed'], S_['pokemon_new'], f'   ({S_["species"]} species, {S_["forms"]} other forms; roster: {roster_src})')
row('Moves', S_['moves'], S_['moves_changed'], S_['moves_new'], f'   ({S_["moves_removed"]} removed)' if removed_moves else '')
row('Abilities', S_['abilities'], S_['abilities_changed'], S_['abilities_new'])
row('Machines', S_['machines'], S_['machines_changed'], 0, f'   ({S_["tms"]} TMs, {S_["hms"]} HMs)')
row('Move lists', S_['pokemon'], sum(1 for n in h_learn if POKE_N.get(n) in POKE and not POKE[POKE_N.get(n)].get('new')), sum(1 for n in h_learn if POKE_N.get(n) in new_poke))
row('Evolutions', S_['evolutions'], S_['evolutions_changed'], 0)
row('Places', S_['places'], 0, S_['places_hack'], f'   ({S_["encounter_rows"]:,} rows, {S_["pokemon_found"]} Pokémon found)' + ('   base game\'s encounters replaced' if h_enc.get('$replace') else ''))
row('Items', S_['items'], S_['items_changed'], S_['items_new'])
other = collections.Counter(learn_why[i]['level'].split(' (')[0] for i in POKE if not POKE[i].get('new') and not learn_why[i]['level'].startswith(('base game', 'hack')))
if other: print('  Move lists taken from another game because the base game lacks the Pokémon: ' + ', '.join(f'{g} ×{n}' for g, n in other.most_common()))
if sum(dropped_machine.values()): print(f'  {sum(dropped_machine.values())} inherited machine moves left out (the move is not on a machine in this pack), on {len(dropped_machine)} Pokémon')
if IDS != ids_before: print(f'  ids.json: {len(IDS) - len(ids_before)} new id(s) given. Commit ids.json.')
print('  not in the pack: ' + ('' if npcs_out else 'NPCs (hack/npcs.json: gifts, trades, shops, tutors\' places), ') + 'older wordings, pictures of new Pokémon' + ('' if PACK.get('calc') else ', calculators'))
if WARNINGS:
    print(f'\n{len(WARNINGS)} warning{"s" if len(WARNINGS) != 1 else ""}:')
    for w in WARNINGS: print('  ' + w)
print(f'\nNext: python3 scripts/check_pack.py {os.path.relpath(out_path)}')
