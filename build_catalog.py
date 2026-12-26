#!/usr/bin/env python3
"""Build the library's directory page from the folders in books/, and check books before they are merged.

Usage:
  python build_catalog.py           rewrite index.html and the book directory in README.md
  python build_catalog.py --check   only check the books (runs on every pull request)

Each book is one folder in books/:
  books/<folder>/index.html   the book, built with teach-me-everything
  books/<folder>/about.json   {"author": "your-github-username", "added": "YYYY-MM-DD", "category": "<a category below>"}
  books/<folder>/source/      optional: book.json, topics/ and widgets/, so others can improve it
Title, subtitle, subject, purpose, look and the counts are read from the book itself.
The directory groups books by category (in the order of CATEGORIES) and lists them A to Z.
"""
import argparse, html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS = os.path.join(HERE, 'books')
SITE = 'https://atharva557.github.io/book-library/'
REPO = 'https://github.com/atharva557/book-library'
SKILL_URL = 'https://github.com/atharva557/teach-me-everything'
# GoatCounter site code (the "xyz" in xyz.goatcounter.com). It counts visits to this directory page and clicks
# on Read and Download, with no cookies. Leave it empty for no counter. Books themselves never get one.
GOATCOUNTER = 'atharva55'
PURPOSE = {'exam': 'Exam prep', 'course': 'Course', 'interest': 'For interest', 'work': 'For work'}
LOOKS = ('modern', 'notebook', 'library')
MAX_MB = 10
CATEGORIES = ['AI and machine learning', 'Computer science', 'Data and statistics', 'Mathematics',
              'Science and engineering', 'Business, finance and economics', 'History, society and culture',
              'Languages and writing', 'Other']
# A book may load only its fonts and the KaTeX math library from outside.
ALLOWED_HOSTS = {'fonts.googleapis.com', 'fonts.gstatic.com', 'cdn.jsdelivr.net'}
SLUG = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
HANDLE = re.compile(r'^[A-Za-z0-9](-?[A-Za-z0-9]){0,38}$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
DATA = re.compile(r'<script id="book-data" type="application/json">(.*?)</script>', re.S)
EXTERNAL = re.compile(r'<(script|link|iframe|img|object|embed|audio|video|source|form)\b[^>]*?\b(src|href|data|action)\s*=\s*["\']?(https?:)?//([^/"\'\s>]+)', re.I)
RISKY = [(re.compile(p), name) for p, name in (
    # KaTeX, inside books made with v1.3 or later, defines its own method: fetch(){...}. That is not a call.
    (r'(?<![\w$.])fetch\s*\((?!\s*\)\s*\{)|\b(?:window|self|globalThis)\.fetch\b', 'fetch() (network request)'),
    (r'\bXMLHttpRequest\b', 'XMLHttpRequest (network request)'),
    (r'\bWebSocket\b', 'WebSocket (network connection)'),
    (r'\bsendBeacon\b', 'sendBeacon (network request)'),
    (r'\bEventSource\b', 'EventSource (network connection)'),
    (r'document\.cookie', 'document.cookie'),
    (r'(?<![\w$.])eval\s*\(', 'eval()'),
    (r'(?<![\w$.])import\s*\(', 'dynamic import()'),
    (r'\blocation\.(?:href|assign|replace)\s*\(?\s*=?\s*["\']https?:', 'redirect to another site'),
    (r'(?i)<iframe\b|createElement\(\s*["\']iframe', 'an <iframe>'),
    (r'(?i)<form\b|createElement\(\s*["\']form', 'a <form>'),
)]
SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S | re.I)
MARKUP_RISKY = [(re.compile(r'(?i)<iframe\b'), 'an <iframe>'), (re.compile(r'(?i)<form\b'), 'a <form>')]


def esc(s):
    return html.escape(str(s or ''), quote=True)


def plain(s):
    """Strip the book markup (**bold**, *italic*, `code`, [[links]], $math$) for catalog text."""
    s = re.sub(r'\[\[([^\]|]+)\|([^\]]+)\]\]', r'\2', str(s or ''))
    s = re.sub(r'\[\[([^\]]+)\]\]', r'\1', s)
    return re.sub(r'[*_`$]', '', s).strip()


def short(s, n=120):
    s = plain(s)
    return s if len(s) <= n else s[:n].rsplit(' ', 1)[0].rstrip(',;:') + '…'


def check_book(entry, errors, warnings):
    """Validate one book folder. Returns the book's data, or None."""
    folder, author, added = entry.get('folder'), entry.get('author'), entry.get('added')
    if not SLUG.match(folder):
        errors.append(f'books/{folder}/: the folder name must be lowercase words joined by hyphens, like "how-llms-work"'); return None
    if 'about_error' in entry:
        errors.append(f'{folder}: {entry["about_error"]}'); return None
    if not isinstance(author, str) or not HANDLE.match(author):
        errors.append(f'{folder}: "author" in about.json must be your GitHub username')
    if not isinstance(added, str) or not DATE.match(added):
        errors.append(f'{folder}: "added" in about.json must be a date like 2026-12-15')
    if entry.get('category') not in CATEGORIES:
        errors.append(f'{folder}: "category" in about.json must be one of: ' + '; '.join(CATEGORIES))
    d = os.path.join(BOOKS, folder)
    path = os.path.join(d, 'index.html')
    if not os.path.isfile(path):
        errors.append(f'{folder}: no file at books/{folder}/index.html'); return None
    extra = sorted(set(os.listdir(d)) - {'index.html', 'about.json', 'source'})
    if extra:
        errors.append(f'{folder}: only index.html, about.json and an optional source/ folder belong here, found: {", ".join(extra)}')
    with open(path, 'rb') as fh:  # count as stored in git (LF), so Windows and CI builds agree
        size = len(fh.read().replace(b'\r\n', b'\n'))
    if size > MAX_MB * 1024 * 1024:
        errors.append(f'{folder}: index.html is {size / 1048576:.1f} MB; the limit is {MAX_MB} MB')
    text = open(path, encoding='utf-8', errors='replace').read()
    m = DATA.search(text)
    if not m:
        errors.append(f'{folder}: index.html is not a teach-me-everything book (no book-data block)'); return None
    try:
        book = json.loads(m.group(1))
    except ValueError as e:
        errors.append(f'{folder}: the book-data block is not valid JSON ({e})'); return None
    meta = book.get('meta') or {}
    if not meta.get('title'):
        errors.append(f'{folder}: the book has no title (meta.title)')
    if not book.get('topics'):
        errors.append(f'{folder}: the book has no chapters')
    if not book.get('sources'):
        warnings.append(f'{folder}: the book cites no sources; readers cannot check it')
    code = text[:m.start()] + text[m.end():]  # the page and its scripts, without the book's own text
    for tag, _, _, host in EXTERNAL.findall(code):
        if host.lower() not in ALLOWED_HOSTS:
            errors.append(f'{folder}: a <{tag.lower()}> loads from {host}; books may load only fonts and KaTeX from outside')
    # Code is checked only inside real <script> blocks, so a book that teaches fetch() or <iframe> in its text is fine.
    js = '\n'.join(body for attrs, body in SCRIPT.findall(code) if 'application/json' not in attrs.lower())
    markup = SCRIPT.sub('', code)
    found = [name for rx, name in RISKY if rx.search(js)] + [name for rx, name in MARKUP_RISKY if rx.search(markup)]
    for name in dict.fromkeys(found):
        errors.append(f'{folder}: the page uses {name}. Books must work without contacting other sites; remove it, or explain in the pull request why it is needed')
    return {'entry': entry, 'book': book, 'size': size}


def anchor(cat):
    return 'cat-' + re.sub(r'[^a-z0-9]+', '-', cat.lower()).strip('-')


def facts(item):
    entry, book, size = item['entry'], item['book'], item['size']
    meta, topics = book.get('meta') or {}, book.get('topics') or []
    unit = (meta.get('unitName') or 'Chapter').lower()
    n, hours = len(topics), sum(t.get('minutes') or 0 for t in topics) / 60
    title = plain(meta.get('title') or entry['folder'])
    return {
        'folder': entry['folder'], 'author': entry.get('author', ''), 'category': entry.get('category'),
        'title': title, 'subtitle': plain(meta.get('subtitle')), 'subject': plain(meta.get('subject')),
        'purpose': PURPOSE.get(meta.get('purpose'), ''), 'size': size, 'n': n,
        'look': meta.get('look') if meta.get('look') in LOOKS else 'modern',
        'length': f'{n} {unit}s' if n != 1 else f'1 {unit}',
        'time': f'about {hours:.0f} h' if hours >= 1.5 else f'about {hours * 60:.0f} min',
        'examples': sum(len(t.get('examples') or []) for t in topics),
        'questions': sum(len(t.get('quiz') or []) for t in topics) + len(book.get('bank') or []),
        'file': re.sub(r'[^A-Za-z0-9]+', '-', title).strip('-') + '.html',
        'chapters': ' '.join(plain(t.get('title')) + ' ' + plain(t.get('summary')) for t in topics),
    }


def clicks(name):
    """Tag a link so GoatCounter counts clicks on it as the event `name` (nothing when the counter is off)."""
    return f' data-goatcounter-click="{esc(name)}"' if GOATCOUNTER else ''


def row(f):
    href = f"books/{f['folder']}/"
    read, dl = clicks(f"read/{f['folder']}"), clicks(f"download/{f['folder']}")
    # search covers chapter titles and the folder name too, so 'dbms' or 'normalisation' finds the right book
    search = ' '.join([f['title'], f['subtitle'], f['subject'], f['category'], f['purpose'], f['author'], f['folder'].replace('-', ' '), f['chapters']]).lower()
    meta = ' · '.join(x for x in [f['purpose'], f['length'], f['time'],
                                  f"{f['examples']} examples" if f['examples'] else '',  # a book without any says nothing
                                  f"{f['questions']} questions" if f['questions'] else ''] if x)
    return f"""
      <article class="book" data-q="{esc(search)}">
        <a class="cover cover-{f['look']}" href="{esc(href)}" tabindex="-1" aria-hidden="true"{read}>
          <span class="c-title"><span><span class="hl">{esc(f['title'])}</span></span></span>
        </a>
        <div class="info">
          <h3><a href="{esc(href)}"{read}>{esc(f['title'])}</a></h3>
          <p class="sub">{esc(short(f['subtitle'], 170))}</p>
          <p class="meta">{esc(meta)} · by <a href="https://github.com/{esc(f['author'])}">@{esc(f['author'])}</a></p>
          <div class="actions">
            <a class="btn pri" href="{esc(href)}"{read}>Read</a>
            <a class="btn" href="{esc(href)}index.html" download="{esc(f['file'])}"{dl}>Download <span class="kb">({f['size'] / 1024:.0f} KB)</span></a>
          </div>
        </div>
      </article>"""


def grouped(items):
    """[(category, [facts, ...]), ...] in CATEGORIES order, each list A to Z, empty categories left out."""
    fs = sorted((facts(it) for it in items), key=lambda f: f['title'].lower())
    return [(c, [f for f in fs if f['category'] == c]) for c in CATEGORIES if any(f['category'] == c for f in fs)]


def directory_html(groups):
    chips = ''.join(f'<a class="chip" href="#{anchor(c)}">{esc(c)} <span>{len(fs)}</span></a>' for c, fs in groups)
    sections = ''.join(
        f'\n    <section class="cat" id="{anchor(c)}">\n      <h2>{esc(c)} <span class="n">{len(fs)}</span></h2>' +
        ''.join(row(f) for f in fs) + '\n    </section>' for c, fs in groups)
    return chips, sections


def readme_directory(groups):
    n = sum(len(fs) for _, fs in groups)
    out = [f'{n} book{"" if n == 1 else "s"} in {len(groups)} categor{"y" if len(groups) == 1 else "ies"}. '
           f'Search them on the [library page]({SITE}).']
    cell = lambda s: str(s).replace('|', '\\|')
    for c, fs in groups:
        out += ['', f'### {c}', '', '| Book | Purpose | Length | Read | Added by |', '|---|---|---|---|---|']
        for f in fs:
            out.append(f"| **{cell(f['title'])}**<br>{cell(short(f['subtitle']))} | {f['purpose']} | {f['length']} | "
                       f"[Read online]({SITE}books/{f['folder']}/) · [HTML file]({REPO}/blob/main/books/{f['folder']}/index.html) | "
                       f"[@{f['author']}](https://github.com/{f['author']}) |")
    return '\n'.join(out)


PAGE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Study library</title>
<meta name="description" content="A free directory of interactive study books, grouped by subject. Each book is one HTML file for phone and PC.">
<meta property="og:title" content="Study library">
<meta property="og:description" content="Free interactive study books with examples, quizzes and flashcards, grouped by subject. Read online or download one file.">
<meta property="og:type" content="website">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@700;800&family=Patrick+Hand&family=Cormorant+Garamond:wght@600&display=swap">
<style>
:root{--bg:#f5f6f8;--card:#fff;--ink:#16202a;--soft:#4f5d6b;--line:#dde2e8;--accent:#0f6e72;--tag:#eef1f4}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--ink:#e6edf3;--soft:#9aa7b4;--line:#2b333d;--accent:#4fc1c4;--tag:#212a34}}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif}
a{color:inherit}
.wrap{max-width:1000px;margin:0 auto;padding:56px 24px 40px}
header h1{font:800 clamp(2rem,5vw,2.8rem)/1.1 "Plus Jakarta Sans",Inter,sans-serif;margin:0 0 12px;letter-spacing:-.02em}
header p{margin:0;color:var(--soft);max-width:640px}
.actions{display:flex;gap:10px;flex-wrap:wrap}
header .actions{margin-top:20px}
.btn{display:inline-block;padding:8px 15px;border-radius:9px;border:1px solid var(--line);background:var(--card);text-decoration:none;font-weight:600;font-size:.9rem}
.btn:hover{border-color:var(--accent)}
.btn.pri{background:var(--accent);border-color:var(--accent);color:#fff}
@media (prefers-color-scheme:dark){.btn.pri{color:#06191a}}
a:focus-visible,input:focus-visible{outline:3px solid var(--accent);outline-offset:2px}

.tools{position:sticky;top:0;z-index:5;background:var(--bg);padding:16px 0 12px;margin-top:28px;border-bottom:1px solid var(--line)}
.search{width:100%;font:inherit;font-size:1rem;padding:11px 14px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink)}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.chip{font-size:.82rem;font-weight:600;text-decoration:none;background:var(--tag);color:var(--soft);padding:4px 11px;border-radius:99px;white-space:nowrap}
.chip span{opacity:.7;margin-left:2px}
.chip:hover{color:var(--ink)}
.count{margin:14px 0 0;font-size:.8rem;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--soft)}

.cat{margin-top:34px;scroll-margin-top:150px}
.cat h2{font:700 1.15rem/1.3 "Plus Jakarta Sans",Inter,sans-serif;margin:0 0 12px;display:flex;align-items:baseline;gap:8px}
.cat h2 .n{font:600 .8rem Inter,sans-serif;color:var(--soft)}
.book{display:grid;grid-template-columns:86px 1fr;gap:20px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-bottom:12px}
.info h3{margin:0 0 2px;font-size:1.08rem;line-height:1.3}
.info h3 a{text-decoration:none}
.info h3 a:hover{text-decoration:underline}
.sub{margin:0 0 6px;color:var(--soft);font-size:.93rem}
.meta{margin:0 0 10px;font-size:.84rem;color:var(--soft)}
.none{color:var(--soft);margin-top:30px}

/* small covers, each drawn in the book's own look */
.cover{position:relative;display:flex;aspect-ratio:3/4;border-radius:4px 7px 7px 4px;overflow:hidden;text-decoration:none;
  box-shadow:inset 4px 0 0 rgba(0,0,0,.12),0 4px 12px rgba(0,0,0,.14)}
.c-title{display:flex;align-items:center;width:100%;min-height:0}
.c-title>span{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:5;overflow:hidden;overflow-wrap:anywhere}
.cover-modern{background:#fff;color:#16202a;padding:12px 8px 8px;border-top:6px solid #0f6e72}
.cover-modern .c-title{font:800 .72rem/1.15 "Plus Jakarta Sans",Inter,sans-serif}
.cover-notebook{color:#1d2a3a;padding:8px 6px 8px 15px;
  background:linear-gradient(90deg,transparent 10px,#f0a8a8 10px,#f0a8a8 11px,transparent 11px),
    linear-gradient(#dfe9f6 1px,transparent 1px) 0 0/8px 8px,linear-gradient(90deg,#dfe9f6 1px,#fff 1px) 0 0/8px 8px}
.cover-notebook .c-title{font:.86rem/1.12 "Patrick Hand",cursive}
.cover-notebook .c-title .hl{background:linear-gradient(transparent 55%,#ffe066 55%);box-decoration-break:clone;-webkit-box-decoration-break:clone}
.cover-library{background:radial-gradient(circle at 50% 30%,#1c2f57,#0b1630);color:#f3e6c4;padding:8px 7px;text-align:center}
.cover-library::before{content:"";position:absolute;inset:4px;border:1px solid rgba(212,175,95,.55);border-radius:3px}
.cover-library .c-title{justify-content:center;font:600 .86rem/1.12 "Cormorant Garamond",Georgia,serif}

footer{margin-top:48px;padding-top:20px;border-top:1px solid var(--line);color:var(--soft);font-size:.88rem}
footer p{margin:4px 0}
@media (max-width:600px){
  .wrap{padding:36px 16px 32px}
  .book{grid-template-columns:64px 1fr;gap:14px;padding:14px}
  .btn .kb{display:none}
  .tools{position:static}
  .chips{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:none}
  .cover .c-title>span{-webkit-line-clamp:4}
  .cover-modern .c-title{font-size:.58rem}
  .cover-notebook .c-title,.cover-library .c-title{font-size:.7rem}
}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>Study library</h1>
  <p>A free directory of interactive study books, grouped by subject. Each book has explanations at three levels, worked examples, quizzes and flashcards, and is a single HTML file you can read here, keep or send to a friend. Anyone can add a book.</p>
  <div class="actions">
    <a class="btn pri" href="__SKILL__#install"__MAKE_TOP__>Make your own book</a>
    <a class="btn" href="__REPO__/blob/main/CONTRIBUTING.md">Add a book</a>
    <a class="btn" href="__REPO__/issues/new?template=book-request.yml">Request a book</a>
  </div>
</header>
<div class="tools">
  <input class="search" id="q" type="search" placeholder="Search by title, subject or author" aria-label="Search books" autocomplete="off">
  <nav class="chips" aria-label="Categories">__CHIPS__</nav>
  <p class="count" id="count" aria-live="polite">__COUNT__</p>
</div>
<main>__SECTIONS__
  <p class="none" id="none" hidden>No book on this yet. <a href="__SKILL__#install"__MAKE_EMPTY__><b>Make it yourself with Claude</b></a>: give it the topic or your own notes and slides, and it writes a book like these. Or <a href="__REPO__/issues/new?template=book-request.yml">request one</a>.</p>
</main>
<footer>
  <p>Books are made with <a href="__SKILL__">teach-me-everything</a>, a Claude skill, and added by the people named on each one. <a href="__REPO__">Source on GitHub</a>.</p>
  <p>The books are written with AI from the sources each one cites. They can contain mistakes, so check anything important against those sources, and <a href="__REPO__/issues/new?template=mistake.yml">report a mistake</a> if you find one.</p>__COUNTER_NOTE__
</footer>
</div>__COUNTER__
<script>
(function () {
  var q = document.getElementById('q'), count = document.getElementById('count'), none = document.getElementById('none');
  var all = count.textContent;
  q.addEventListener('input', function () {
    var words = q.value.toLowerCase().split(/\\s+/).filter(Boolean), shown = 0;
    document.querySelectorAll('.cat').forEach(function (sec) {
      var n = 0;
      sec.querySelectorAll('.book').forEach(function (b) {
        var hit = words.every(function (w) { return b.dataset.q.indexOf(w) !== -1; });
        b.hidden = !hit; if (hit) n++;
      });
      sec.hidden = n === 0; shown += n;
    });
    count.textContent = words.length ? shown + (shown === 1 ? ' book matches' : ' books match') : all;
    none.hidden = shown !== 0;
  });
})();
</script>
</body>
</html>
'''


def main():
    ap = argparse.ArgumentParser(description='Build or check the library catalog.')
    ap.add_argument('--check', action='store_true', help='only check the books; write nothing')
    a = ap.parse_args()
    errors, warnings = [], []
    entries = []
    for d in sorted(os.listdir(BOOKS)) if os.path.isdir(BOOKS) else []:
        if not os.path.isdir(os.path.join(BOOKS, d)):
            errors.append(f'books/{d}: only folders belong in books/, one per book'); continue
        entry = {'folder': d}
        ap_ = os.path.join(BOOKS, d, 'about.json')
        try:
            about = json.load(open(ap_, encoding='utf-8'))
            if not isinstance(about, dict):
                raise ValueError('it must be an object like {"author": "...", "added": "..."}')
            entry.update({k: about.get(k) for k in ('author', 'added', 'category')})
        except FileNotFoundError:
            entry['about_error'] = 'no about.json; add one with {"author": "your-github-username", "added": "YYYY-MM-DD", "category": "..."}'
        except ValueError as e:
            entry['about_error'] = f'about.json is not valid: {e}'
        entries.append(entry)
    items = [it for it in (check_book(e, errors, warnings) for e in entries) if it]
    for w in warnings:
        print('WARN ', w)
    for e in errors:
        print('ERROR', e)
    if errors:
        sys.exit(f'{len(errors)} problem(s). See CONTRIBUTING.md.')
    if a.check:
        print(f'All {len(items)} book(s) look good.'); return
    if GOATCOUNTER and not SLUG.match(GOATCOUNTER):
        sys.exit(f'GOATCOUNTER must be just the site code, like "book-library", not {GOATCOUNTER!r}')
    groups = grouped(items)
    n = len(items)
    chips, sections = directory_html(groups)
    counter = note = ''
    if GOATCOUNTER:
        counter = f'\n<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
        note = ('\n  <p>This page counts visits and clicks with <a href="https://www.goatcounter.com/">GoatCounter</a>: '
                'no cookies and no personal data. The books themselves count nothing.</p>')
    page = (PAGE.replace('__COUNTER_NOTE__', note).replace('__COUNTER__', counter)
                .replace('__MAKE_TOP__', clicks('make-your-own/top')).replace('__MAKE_EMPTY__', clicks('make-your-own/search'))
                .replace('__CHIPS__', chips).replace('__SECTIONS__', sections).replace('__SKILL__', SKILL_URL)
                .replace('__REPO__', REPO)
                .replace('__COUNT__', f'{n} book{"" if n == 1 else "s"} in {len(groups)} categor{"y" if len(groups) == 1 else "ies"}'))
    open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8', newline='\n').write(page)
    rp = os.path.join(HERE, 'README.md')
    readme = open(rp, encoding='utf-8').read()
    start, end = '<!-- BOOKS:START -->', '<!-- BOOKS:END -->'
    if start not in readme or end not in readme:
        sys.exit('README.md is missing the <!-- BOOKS:START --> and <!-- BOOKS:END --> markers')
    readme = readme[:readme.index(start) + len(start)] + '\n' + readme_directory(groups) + '\n' + readme[readme.index(end):]
    open(rp, 'w', encoding='utf-8', newline='\n').write(readme)
    print(f'Wrote index.html and the README directory: {n} book(s) in {len(groups)} categories.')


if __name__ == '__main__':
    main()
