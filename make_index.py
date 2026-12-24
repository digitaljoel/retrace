"""Write index.html: a list of every round page in a folder, newest first, and what comparing rounds needs.

    python make_index.py [folder]            (default: this folder)

Everything it shows is read back out of the round pages themselves, and it links to them by relative
path, so the folder works the same opened from disk or served from a bucket.

Rounds on the same course can be opened together. Next to each page goes a small .js file with just its
shots, tees and pins, which another round's page loads; it's a script because a page opened from disk isn't
allowed to read other files. Pages built before a viewer change that comparing needs get the current viewer
around the data they already hold, without rebuilding the round.
"""
import datetime as dt, html, json, os, re, sys
from pathlib import Path
from urllib.parse import quote

INDEX = "index.html"
MARKER = '<script type="application/json" id="round-data">'


TEMPLATE = Path(__file__).resolve().parent / "viewer.template.html"
VERSION = re.compile(r'<meta name="retrace-viewer" content="(\d+)">')
SIDECAR = "(window.RETRACE_ROUNDS ||= {})["


def round_page(data):
    """A complete page (doctype, UTF-8, viewport) around a round's JSON, which must have its "</" escaped,
    so it opens straight from disk or from a Cloud Storage bucket."""
    head = ('<!doctype html>\n<html lang="en">\n<head>\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n')
    return head + TEMPLATE.read_text(encoding="utf-8").replace("__ROUND_DATA__", data) + "\n</html>\n"


def viewer_version(text):
    m = VERSION.search(text)
    return int(m.group(1)) if m else 0


def replace_file(path, raw):
    """Write a file in one step, leaving it untouched if nothing changed."""
    path = Path(path)
    if path.exists() and path.read_bytes() == raw:
        return
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)


def sidecar(stem, data):
    """The script another page loads to show this round's shots on its own course."""
    course = data["course"]
    keep = {"roundId": data["roundId"], "played": data["played"], "playedDay": data["playedDay"],
            "clubNames": data.get("clubNames"), "players": data["players"],
            "course": {k: course.get(k) for k in ("key", "origin", "teeType", "holes")}}
    return f"{SIDECAR}{json.dumps(stem)}] = {json.dumps(keep, separators=(',', ':'))};\n".encode("ascii")


def read_round(path, latest=0):
    """A summary of one round page, or None if the file isn't one. Also writes the page's .js file, and gives the
    page the current viewer if its own is older than version `latest`."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    start = text.find(MARKER)
    if start < 0:
        return None
    start += len(MARKER)
    try:
        data, end = json.JSONDecoder().raw_decode(text, start)
    except ValueError:
        return None  # the template itself, or a damaged page
    course = data["course"]
    stem = path.stem if re.fullmatch(r"[A-Za-z0-9_.-]+", path.stem) else ""   # what the viewer accepts in a link
    try:
        if viewer_version(text[:start]) < latest:
            replace_file(path, round_page(text[start:end]).encode("utf-8"))
        if stem:
            replace_file(path.with_suffix(".js"), sidecar(stem, data))
    except OSError as e:   # still worth listing, but not comparing
        print(f"{path.name}: {e}", file=sys.stderr)
        stem = ""
    players = []
    for p in data["players"]:
        played = [(h, c) for h, c in zip(p["holes"], course["holes"]) if h and h["complete"]]
        strokes = sum(h["strokes"] for h, _ in played)
        par = sum(c["par"] for _, c in played)
        players.append({"name": p["name"], "strokes": strokes, "to_par": strokes - par, "thru": len(played)})
    players.sort(key=lambda p: (-p["thru"], p["to_par"]))
    return {"file": path.name, "stem": stem, "key": course.get("key") or course["name"], "gkd": bool(course.get("gkd")),
            "real": data["terrain"].get("source") == "lidar", "course": course["name"], "location": course.get("location") or "",
            "holes": len(course["holes"]), "played": data["played"], "day": data["playedDay"], "players": players}


def read_rounds(folder):
    rounds = []
    latest = viewer_version(TEMPLATE.read_text(encoding="utf-8"))
    for path in sorted(Path(folder).glob("*.html")):
        if path.name == INDEX:
            continue
        try:
            r = read_round(path, latest)
        except (OSError, KeyError, TypeError) as e:
            print(f"skipping {path.name}: {e}", file=sys.stderr)
            continue
        if r:
            rounds.append(r)
    rounds.sort(key=lambda r: r["played"], reverse=True)
    return rounds


def to_par_text(n):
    return "E" if n == 0 else f"{n:+d}".replace("-", "−")


def nice_day(day):
    d = dt.datetime.strptime(day, "%Y-%m-%d")
    return f"{d:%b} {d.day}, {d.year}"


def row_html(r):
    e = html.escape
    scores = []
    for p in r["players"]:
        if p["thru"] == 0:
            score = '<span class="thru">no holes finished</span>'
        else:
            cls = "par under" if p["to_par"] < 0 else "par"
            thru = f'<span class="thru">thru {p["thru"]}</span>' if p["thru"] < r["holes"] else ""
            score = f'<b>{p["strokes"]}</b><span class="{cls}">{to_par_text(p["to_par"])}</span>{thru}'
        scores.append(f'<li><span class="who">{e(p["name"])}</span><span class="score">{score}</span></li>')
    place = f'{r["holes"]} holes' + (f' · {e(r["location"])}' if r["location"] else "")
    tick = ""
    if r["stem"]:
        tick = (f'<label class="tick" hidden><input type="checkbox" value="{e(r["stem"], quote=True)}" '
                f'aria-label="Compare the round of {e(nice_day(r["day"]))}"></label>')
    names = json.dumps([p["name"] for p in r["players"]])
    return (f'<li class="round" data-course="{e(r["key"], quote=True)}" data-holes="{r["holes"]}" '
            f'data-players="{e(names, quote=True)}" '
            f'data-real="{int(r["real"])}">{tick}<a href="{quote(r["file"])}">'
            f'<time datetime="{e(r["day"])}">{e(nice_day(r["day"]))}</time>'
            f'<span class="course"><strong>{e(r["course"])}</strong><small>{place}</small></span>'
            f'<ul class="players">{"".join(scores)}</ul></a></li>')


def page_html(rounds):
    # one entry per course, by GSPro's key: its name can differ between rounds built with and without a course file
    names = {}
    for r in sorted(rounds, key=lambda r: (r["gkd"], r["played"])):
        names[r["key"]] = r["course"]
    courses = sorted(names, key=lambda k: names[k])
    count = f'{len(rounds)} round{"" if len(rounds) == 1 else "s"}'
    picker = ""
    if len(courses) > 1:
        options = "".join(f'<option value="{html.escape(c, quote=True)}">{html.escape(names[c])}</option>' for c in courses)
        picker = ('<div class="picker"><button class="quiet" id="all-courses" type="button" hidden>← All courses</button>'
                  f'<label class="pick">Course <select id="course"><option value="">All courses</option>{options}</select></label></div>')
    if rounds:
        body = f'<ol class="rounds">{"".join(row_html(r) for r in rounds)}</ol>'
    else:
        body = '<p class="empty">No rounds yet. Finish a round in GSPro and it will show up here.</p>'
    return PAGE.replace("__COUNT__", count).replace("__PICKER__", picker).replace("__BODY__", body)


def write_index(folder):
    """Write the folder's index.html, leaving it untouched if nothing changed. Returns the round count."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rounds = read_rounds(folder)
    replace_file(folder / INDEX, page_html(rounds).encode("utf-8"))
    return len(rounds)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Retrace</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Big+Shoulders+Display:wght@700;800;900&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<script>
try { const t = localStorage.getItem('gspro-viewer-theme'); if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t); } catch (e) { /* follow the system */ }
</script>
<style>
:root {
  --sky-top: #8DBCD8; --sky-bottom: #E4ECE3; --panel: rgba(249, 251, 247, 0.93); --hover: #FFFFFF;
  --ink: #14211A; --ink-2: #54655C; --line: rgba(20, 33, 26, 0.13); --under: #C32F25; --focus: #1D63D6;
  --shadow: 0 10px 30px rgba(18, 38, 30, 0.16), 0 1px 2px rgba(18, 38, 30, 0.12);
  --f-display: "Big Shoulders Display", "Arial Narrow", Impact, sans-serif;
  --f-body: Archivo, "Helvetica Neue", Arial, sans-serif;
  --f-data: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --sky-top: #07111A; --sky-bottom: #263A41; --panel: rgba(15, 23, 26, 0.91); --hover: #1A272B;
    --ink: #E3ECE6; --ink-2: #97AAA1; --line: rgba(227, 236, 230, 0.14); --under: #FF7B6B; --focus: #84B4FF;
    --shadow: 0 10px 30px rgba(0, 0, 0, 0.45), 0 1px 2px rgba(0, 0, 0, 0.4);
    color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --sky-top: #07111A; --sky-bottom: #263A41; --panel: rgba(15, 23, 26, 0.91); --hover: #1A272B;
  --ink: #E3ECE6; --ink-2: #97AAA1; --line: rgba(227, 236, 230, 0.14); --under: #FF7B6B; --focus: #84B4FF;
  --shadow: 0 10px 30px rgba(0, 0, 0, 0.45), 0 1px 2px rgba(0, 0, 0, 0.4);
  color-scheme: dark;
}
[hidden] { display: none !important; }
* { box-sizing: border-box; }
body {
  margin: 0; min-height: 100vh; color: var(--ink); font-family: var(--f-body); -webkit-font-smoothing: antialiased;
  background: linear-gradient(180deg, var(--sky-top) 0%, var(--sky-bottom) 72%) fixed;
}
.wrap { max-width: 860px; margin: 0 auto; padding: 40px 16px 56px; }
header { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 12px 24px; margin-bottom: 20px; }
h1 { font: 900 56px/0.95 var(--f-display); letter-spacing: 0.02em; text-transform: uppercase; margin: 0; }
.count { font: 500 13px/1.3 var(--f-data); color: var(--ink-2); margin: 6px 0 0; }
.pick { font: 500 13px/1 var(--f-body); color: var(--ink-2); display: flex; align-items: center; gap: 8px; }
select { font: 500 14px/1.2 var(--f-body); color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; max-width: 62vw; }
ol, ul { list-style: none; margin: 0; padding: 0; }
.rounds { display: grid; gap: 10px; }
.round a {
  display: grid; grid-template-columns: 96px minmax(0, 1fr) minmax(190px, auto); gap: 8px 18px; align-items: center;
  padding: 15px 18px; color: inherit; text-decoration: none; background: var(--panel); border-radius: 12px; box-shadow: var(--shadow);
  transition: background 0.12s ease, transform 0.12s ease;
}
.round a:hover { background: var(--hover); transform: translateY(-1px); }
a:focus-visible, select:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.round { display: flex; align-items: stretch; gap: 8px; }
.round a { flex: 1; min-width: 0; }
.tick { display: grid; place-items: center; width: 46px; flex: none; cursor: pointer; background: var(--panel); border-radius: 12px; box-shadow: var(--shadow); }
.tick:hover { background: var(--hover); }
.tick:has(:disabled) { opacity: 0.45; cursor: default; }
.tick input { width: 20px; height: 20px; margin: 0; accent-color: var(--focus); cursor: inherit; }
.tick:focus-within { outline: 2px solid var(--focus); outline-offset: 2px; }
.tick input:focus { outline: none; }
.compare {
  position: sticky; bottom: 14px; z-index: 2; margin-top: 14px; padding: 12px 12px 12px 18px; border-radius: 12px;
  display: flex; align-items: center; justify-content: space-between; gap: 14px; background: var(--hover); box-shadow: var(--shadow);
  font-size: 14px; line-height: 1.35;
}
.compare .what { display: grid; gap: 8px; min-width: 0; }
.cast { border: 0; margin: 0; padding: 0; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }
.cast legend { float: left; padding: 0; color: var(--ink-2); }
.cast label { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; overflow-wrap: anywhere; }
.cast input { width: 18px; height: 18px; margin: 0; accent-color: var(--focus); cursor: inherit; flex: none; }
.picker { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; }
.compare .go { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
.quiet { font: 600 14px/1 var(--f-body); color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 11px 14px; cursor: pointer; white-space: nowrap; }
.quiet:hover { background: var(--hover); }
.quiet:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
#compare-go { font: 600 14px/1 var(--f-body); color: #FFFFFF; background: #1D63D6; border: 0; border-radius: 8px; padding: 12px 16px; cursor: pointer; white-space: nowrap; }
#compare-go:disabled { opacity: 0.45; cursor: default; }
#compare-go:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
time { font: 500 12.5px/1.3 var(--f-data); color: var(--ink-2); }
.course { min-width: 0; }
.course strong { display: block; font: 800 25px/1.05 var(--f-display); letter-spacing: 0.02em; text-transform: uppercase; overflow-wrap: anywhere; }
.course small { display: block; font-size: 12.5px; line-height: 1.35; color: var(--ink-2); margin-top: 3px; }
.players { display: grid; gap: 5px; }
.players li { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; }
.who { font-size: 14px; font-weight: 500; min-width: 0; overflow-wrap: anywhere; }
.score { font: 500 13px/1.3 var(--f-data); white-space: nowrap; }
.score b { font-weight: 600; font-size: 15px; }
.par { color: var(--ink-2); margin-left: 7px; }
.par.under { color: var(--under); }
.thru { color: var(--ink-2); font-size: 11.5px; margin-left: 7px; }
.empty { background: var(--panel); border-radius: 12px; box-shadow: var(--shadow); padding: 26px 20px; margin: 0; color: var(--ink-2); }
footer { margin-top: 26px; font-size: 12px; line-height: 1.5; color: var(--ink-2); }
@media (max-width: 640px) {
  .wrap { padding-top: 26px; }
  h1 { font-size: 44px; }
  .round a { grid-template-columns: minmax(0, 1fr); padding: 14px 16px; }
  .players { border-top: 1px solid var(--line); padding-top: 8px; margin-top: 2px; }
}
@media (prefers-reduced-motion: reduce) { .round a { transition: none; } .round a:hover { transform: none; } }
</style>
</head>
<body>
<div class="wrap">
<header>
  <div><h1>Retrace</h1><p class="count" id="count">__COUNT__</p></div>
  __PICKER__
</header>
<main>__BODY__
<div class="compare" id="compare" hidden><span class="what"><span id="compare-text" role="status"></span><fieldset class="cast" id="cast" hidden><legend>Players</legend></fieldset></span><span class="go"><button class="quiet" id="compare-pick" type="button"></button><button id="compare-go" type="button">Compare</button></span></div>
</main>
<footer>Replays of rounds played in the GSPro golf simulator.</footer>
</div>
<script>
const MAX = 4;   // rounds shown together
const $ = id => document.getElementById(id), pick = $('course'), rows = [...document.querySelectorAll('.round')];
const box = r => r.querySelector('.tick input');
const ticked = () => rows.filter(r => box(r) && box(r).checked);
// what one press selects: every round of the course, or the newest ones if there are too many (they're listed newest first)
const quick = () => rows.filter(r => !r.hidden && box(r)).slice(0, MAX);
const quickDone = () => ticked().length === quick().length && quick().every(r => box(r).checked);
// who to compare, asked when the ticked rounds had more than one player between them; whoever is left out stays left
// out next time, in this browser
const SKIP = 'retrace-compare-skip';
let skip = [];
try { const s = JSON.parse(localStorage.getItem(SKIP)); if (Array.isArray(s)) skip = s; } catch (e) { /* nobody left out */ }
const namesIn = rs => [...new Set(rs.flatMap(r => JSON.parse(r.dataset.players)))];
const cast = () => { const all = namesIn(ticked()); return all.length < 2 ? all : all.filter(n => !skip.includes(n)); };
const comparing = () => { const c = cast(); return ticked().filter(r => JSON.parse(r.dataset.players).some(n => c.includes(n))); };
function showCast() {
  const names = namesIn(ticked()), list = $('cast'), had = document.activeElement && document.activeElement.closest('#cast label');
  list.hidden = names.length < 2;
  list.querySelectorAll('label').forEach(l => l.remove());
  for (const n of names) {
    const l = document.createElement('label'), i = document.createElement('input');
    i.type = 'checkbox'; i.checked = !skip.includes(n);
    i.addEventListener('change', () => {
      skip = i.checked ? skip.filter(x => x !== n) : [...skip, n];
      try { localStorage.setItem(SKIP, JSON.stringify(skip)); } catch (e) { /* only for now, then */ }
      updateCompare();
    });
    l.append(i, n); list.append(l);
    if (had && had.textContent === n) i.focus();
  }
}
function updateCompare() {
  showCast();
  const n = ticked().length, m = comparing().length, can = rows.filter(r => !r.hidden && box(r)).length;
  $('compare-pick').textContent = quickDone() ? 'Clear' : can > MAX ? `Select latest ${MAX}` : 'Select all';
  rows.forEach(r => { if (box(r)) box(r).disabled = n >= MAX && !box(r).checked; });
  $('compare-text').textContent = n < 2 ? `Tick 2 to ${MAX} rounds to see them together` : `${n} rounds${n >= MAX ? ' (the most at once)' : ''}`;
  if (n >= 2 && m < 2) $('compare-text').textContent = m ? 'Only one of these rounds has the players you picked' : 'Pick at least one player';
  else if (m < n && n >= 2) $('compare-text').textContent = `${m} of ${n} rounds have the players you picked`;
  $('compare-go').disabled = m < 2;
}
function filterRounds() {
  if (pick) $('all-courses').hidden = pick.value === '';
  rows.forEach(r => (r.hidden = !!pick && pick.value !== '' && r.dataset.course !== pick.value));
  const shown = rows.filter(r => !r.hidden), can = shown.filter(box);
  if (pick) $('count').textContent = shown.length + (shown.length === 1 ? ' round' : ' rounds');
  // rounds can be compared once the list is down to one course
  const on = can.length > 1 && can.every(r => r.dataset.course === can[0].dataset.course);
  rows.forEach(r => { if (box(r)) { box(r).checked = box(r).checked && on && !r.hidden; r.querySelector('.tick').hidden = !on; } });
  $('compare').hidden = !on;
  updateCompare();
}
rows.forEach(r => box(r) && box(r).addEventListener('change', updateCompare));
if (pick) pick.addEventListener('change', filterRounds);
if (pick) $('all-courses').addEventListener('click', () => { pick.value = ''; filterRounds(); pick.focus({ preventScroll: true }); scrollTo(0, 0); });
$('compare-pick').addEventListener('click', () => {
  const want = quickDone() ? [] : quick();
  rows.forEach(r => { if (box(r)) box(r).checked = want.includes(r); });
  updateCompare();
});
$('compare-go').addEventListener('click', () => {
  // the others are drawn on the page with the most holes, then real ground, then the newest (they're listed newest first)
  const sel = comparing(), who = cast(), host = [...sel].sort((a, b) => b.dataset.holes - a.dataset.holes || b.dataset.real - a.dataset.real)[0];
  location.href = `${host.querySelector('a').getAttribute('href')}#with=${sel.filter(r => r !== host).map(r => box(r).value).join(',')}`
    + (who.length < namesIn(sel).length ? `&players=${who.map(encodeURIComponent).join(',')}` : '');
});
filterRounds();
addEventListener('pageshow', filterRounds);   // coming back, the browser may restore the course and the ticks
</script>
</body>
</html>
"""

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(f"{os.path.join(target, INDEX)}: {write_index(target)} round(s)")
