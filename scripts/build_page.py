#!/usr/bin/env python3
"""Make the pack's web page: site/index.html, with the pack beside it.

    python3 scripts/build_page.py [--url https://owner.github.io/repo/]

Run it after build_pack.py. It reads hack/pack.json, hack/notes.md (optional: each "- " line is a limit),
and dist/<id>.summary.json, copies dist/<id>.dexpack into site/, and writes site/index.html with an
"Add to Dexter" button, a download, the link to paste, what is in the pack, its limits and its credits.

The page's address: --url, else "page" in pack.json (the pack file's own address), else
https://<owner>.github.io/<repo>/ from GITHUB_REPOSITORY, which GitHub Actions sets.
Standard library only.
"""
import argparse, html, json, os, re, shutil, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('--hack', default=os.path.join(ROOT, 'hack'))
ap.add_argument('--dist', default=os.path.join(ROOT, 'dist'))
ap.add_argument('--site', default=os.path.join(ROOT, 'site'), help='folder to write (default: site/)')
ap.add_argument('--url', help='public address of the folder the page is served from')
ap.add_argument('--app', default='https://dexter-db.github.io', help="Dexter's address")
args = ap.parse_args()

with open(os.path.join(args.hack, 'pack.json'), encoding='utf-8') as f: P = json.load(f)
pid = P['id']
pack_path, sum_path = os.path.join(args.dist, f'{pid}.dexpack'), os.path.join(args.dist, f'{pid}.summary.json')
if not os.path.exists(pack_path) or not os.path.exists(sum_path):
    sys.exit(f'{pack_path} not found: run scripts/build_pack.py first.')
with open(sum_path, encoding='utf-8') as f: S = json.load(f)

repo = os.environ.get('GITHUB_REPOSITORY', '')
repo_url = P.get('repo') or (f'https://github.com/{repo}' if repo else '')
if args.url: pack_url = args.url.rstrip('/') + f'/{pid}.dexpack'
elif P.get('page'): pack_url = P['page']
elif '/' in repo:
    owner, name = repo.split('/', 1)
    # a repository named <owner>.github.io is served from the root
    pack_url = f'https://{owner.lower()}.github.io/' + ('' if name.lower() == f'{owner.lower()}.github.io' else name + '/') + f'{pid}.dexpack'
else:
    sys.exit('Cannot tell where the pack will be served from. Pass --url https://<owner>.github.io/<repo>/ , or set "page" in pack.json.')
if not pack_url.startswith('https://'): sys.exit(f'The pack address must be https: {pack_url}')
add_url = args.app.rstrip('/') + '/?pack=' + urllib.parse.quote(pack_url, safe='')

limits = []
notes = os.path.join(args.hack, 'notes.md')
if os.path.exists(notes):
    with open(notes, encoding='utf-8') as f:
        limits = [re.sub(r'\s+', ' ', m).strip() for m in re.findall(r'^- (.+(?:\n(?!- |\n|#).+)*)', f.read(), re.M)]
if not P.get('calc'): limits.append('No damage or catch calculator for this game.')
limits.append('Built from what has been published about the game; it can differ from the game itself. Where they disagree, the game is right.')

e = html.escape
n = lambda k: f'{S.get(k, 0):,}'
def extra(*parts): return ': ' + ', '.join(p for p in parts if p) if any(parts) else ''
def cnt(k, word): return f'{n(k)} {word}' if S.get(k) else ''
rows = [
    ('Pokémon', n('pokemon') + extra(f'{n("species")} species', cnt('forms', 'other forms'), cnt('pokemon_changed', 'changed'), cnt('pokemon_new', 'new'))),
    ('Moves', n('moves') + extra(cnt('moves_changed', 'changed'), cnt('moves_new', 'new'), cnt('moves_removed', 'removed'))),
    ('Abilities', n('abilities') + extra(cnt('abilities_changed', 'changed'), cnt('abilities_new', 'new'))),
    ('Machines', f'{n("tms")} TMs, {n("hms")} HMs' + (f', {n("machines_changed")} changed' if S.get('machines_changed') else '')),
    ('Move lists', 'Level-up, machine, tutor and egg moves' + (f'; {n("learnsets_changed")} Pokémon changed' if S.get('learnsets_changed') else '')),
    ('Evolutions', n('evolutions') + extra(cnt('evolutions_changed', 'changed'))),
    ('Encounters', f'{n("places")} places, {n("pokemon_found")} Pokémon' if S.get('places') else 'None'),
    ('Items', n('items') + extra(cnt('items_changed', 'changed'), cnt('items_new', 'new'))),
    ('Starts from', f'{S.get("base", "")} (Gen {S.get("gen", "")} rules)'),
]
def credit(c):
    who = f'<a href="{e(c["url"])}">{e(c["who"])}</a>' if c.get('url', '').startswith('https://') else e(c['who'])
    return f'<li><b>{e(c["what"])}</b>: {who}. <span class="mut">{e(c["terms"])}</span></li>'
credits = ''.join(credit(c) for c in P.get('credits', []))
links = ' · '.join(x for x in (
    f'<a href="{e(repo_url)}">Source</a>' if repo_url else '',
    f'<a href="{e(repo_url)}/issues">Report a mistake or ask for removal</a>' if repo_url else '',
    f'<a href="{e(repo_url)}/blob/main/CREDITS.md">Full credits</a>' if repo_url else '') if x)
desc = P.get('description') or f'{P["name"]} as a data pack for Dexter, the offline Pokédex app.'
page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(P["name"])} pack for Dexter</title>
<meta name="description" content="{e(desc)} Unofficial.">
<style>
:root{{color-scheme:light dark;--bg:#fff;--ink:#16181d;--mut:#5d6470;--line:#e3e6ea;--card:#f3f4f6;--red:#dc1f2e}}
@media (prefers-color-scheme:dark){{:root{{--bg:#14161a;--ink:#f1f2f4;--mut:#9aa1ad;--line:#2a2e35;--card:#1d2026}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
main{{max-width:620px;margin:0 auto;padding:40px 20px 56px}}
.k{{font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--red);margin:0 0 6px}}
h1{{font-size:34px;line-height:1.12;margin:0 0 12px;letter-spacing:-.01em}}
h2{{font-size:20px;margin:36px 0 10px}}
p{{margin:0 0 14px}}
.mut{{color:var(--mut)}}.sm{{font-size:15px}}
.acts{{display:flex;flex-wrap:wrap;gap:10px;margin:24px 0 10px}}
.btn{{flex:1 1 220px;display:flex;align-items:center;justify-content:center;min-height:52px;padding:0 18px;border-radius:12px;font-weight:700;text-decoration:none;background:var(--red);color:#fff;border:1px solid var(--red)}}
.btn.alt{{background:var(--bg);color:var(--ink);border-color:var(--line)}}
table{{width:100%;border-collapse:collapse;font-size:16px}}
td{{padding:9px 0;border-bottom:1px solid var(--line);vertical-align:top}}
td:first-child{{font-weight:600;width:7.5em;padding-right:12px}}
ul{{margin:0 0 14px;padding-left:20px}}li{{margin:0 0 6px}}
code{{font:14px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--card);padding:10px 12px;border-radius:8px;display:block;overflow-wrap:anywhere;user-select:all}}
a{{color:inherit}}
footer{{margin-top:40px;padding-top:18px;border-top:1px solid var(--line)}}
</style>
</head>
<body>
<main>
<p class="k">Data pack for Dexter</p>
<h1>{e(P["name"])}</h1>
<p>{e(desc)} For <a href="{e(args.app)}">Dexter</a>, the offline Pokédex app.</p>
<div class="acts">
  <a class="btn" href="{e(add_url)}">Add to Dexter</a>
  <a class="btn alt" href="{e(pid)}.dexpack" download="{e(pid)}.dexpack">Download file</a>
</div>
<p class="mut sm">Add to Dexter opens the app and asks before adding anything. With the downloaded file: Dexter → gear → Packs → Add file.</p>

<h2>Link</h2>
<p class="sm mut">To paste under Packs → Add link:</p>
<code>{e(pack_url)}</code>

<h2>Contents</h2>
<table>
{chr(10).join(f"<tr><td>{e(a)}</td><td>{e(b)}</td></tr>" for a, b in rows)}
</table>
<p class="mut sm">Version {e(str(P["version"]))} · built {e(S.get("built", ""))} · {S.get("bytes", 0) / 1024:,.0f} KB</p>

<h2>Limits</h2>
<ul class="sm">
{chr(10).join(f"<li>{e(l)}</li>" for l in limits)}
</ul>

<h2>Credits</h2>
<ul class="sm">
{credits}
<li><b>Everything the hack does not change</b>: <a href="https://pokeapi.co">PokéAPI</a> and <a href="https://github.com/smogon/pokemon-showdown">Pokémon Showdown</a>, by way of <a href="https://github.com/dexter-db/dexter-db.github.io">Dexter</a>.</li>
</ul>

<footer class="mut sm">
<p>Unofficial and non-commercial. Not made or endorsed by the makers of {e(P["name"])}, Nintendo, Creatures Inc., GAME FREAK inc. or The Pokémon Company. Contains no game, ROM or patch.</p>
<p>{links}</p>
</footer>
</main>
</body>
</html>
'''
os.makedirs(args.site, exist_ok=True)
shutil.copyfile(pack_path, os.path.join(args.site, f'{pid}.dexpack'))
with open(os.path.join(args.site, 'index.html'), 'w', encoding='utf-8') as f: f.write(page)
open(os.path.join(args.site, '.nojekyll'), 'w').close()
print(f'{os.path.relpath(os.path.join(args.site, "index.html"))} and {pid}.dexpack written')
print(f'  pack link:      {pack_url}')
print(f'  Add to Dexter:  {add_url}')
