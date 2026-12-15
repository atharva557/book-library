#!/usr/bin/env python3
"""Build the library's catalog from the folders in books/, and check books before they are merged.

Usage:
  python build_catalog.py           rewrite index.html and the book table in README.md
  python build_catalog.py --check   only check the books (runs on every pull request)

Each book is one folder in books/:
  books/<folder>/index.html   the book, built with teach-me-everything
  books/<folder>/about.json   {"author": "your-github-username", "added": "YYYY-MM-DD"}
  books/<folder>/source/      optional: book.json, topics/ and widgets/, so others can improve it
Title, subtitle, subject, purpose, look and the counts are read from the book itself.
Newest books are listed first.
"""
import argparse, html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS = os.path.join(HERE, 'books')
SITE = 'https://atharva557.github.io/book-library/'
REPO = 'https://github.com/atharva557/book-library'
SKILL_URL = 'https://github.com/atharva557/teach-me-everything'
PURPOSE = {'exam': 'Exam prep', 'course': 'Course', 'interest': 'For interest', 'work': 'For work'}
LOOKS = ('modern', 'notebook', 'library')
MAX_MB = 10
# A book may load only its fonts and the KaTeX math library from outside.
ALLOWED_HOSTS = {'fonts.googleapis.com', 'fonts.gstatic.com', 'cdn.jsdelivr.net'}
SLUG = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
HANDLE = re.compile(r'^[A-Za-z0-9](-?[A-Za-z0-9]){0,38}$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
DATA = re.compile(r'<script id="book-data" type="application/json">(.*?)</script>', re.S)
EXTERNAL = re.compile(r'<(script|link|iframe|img|object|embed|audio|video|source|form)\b[^>]*?\b(src|href|data|action)\s*=\s*["\']?(https?:)?//([^/"\'\s>]+)', re.I)
RISKY = [(re.compile(p), name) for p, name in (
    (r'(?<![\w$.])fetch\s*\(|\b(?:window|self|globalThis)\.fetch\b', 'fetch() (network request)'),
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


def card(item):
    entry, book, size = item['entry'], item['book'], item['size']
    folder, author = entry['folder'], entry.get('author', '')
    href = f'books/{folder}/'
    meta, topics = book.get('meta') or {}, book.get('topics') or []
    look = meta.get('look') if meta.get('look') in LOOKS else 'modern'
    unit = meta.get('unitName') or 'Chapter'
    n = len(topics)
    hours = sum(t.get('minutes') or 0 for t in topics) / 60
    examples = sum(len(t.get('examples') or []) for t in topics)
    questions = sum(len(t.get('quiz') or []) for t in topics) + len(book.get('bank') or [])
    cards = sum(len(t.get('flashcards') or []) for t in topics)
    title = plain(meta.get('title') or folder)
    purpose = PURPOSE.get(meta.get('purpose'), '')
    stats = [f'{n} {unit.lower()}s' if n != 1 else f'1 {unit.lower()}',
             f'about {hours:.0f} h' if hours >= 1.5 else f'about {hours * 60:.0f} min']
    extra = [f'{examples} worked examples', f'{questions} questions', f'{cards} flashcards']
    file_name = re.sub(r'[^A-Za-z0-9]+', '-', title).strip('-') + '.html'
    return f'''
    <article class="book">
      <a class="cover cover-{look}" href="{esc(href)}" aria-label="Open {esc(title)}">
        <span class="c-kicker">{esc(plain(meta.get('subject')))}</span>
        <span class="c-title"><span><span class="hl">{esc(title)}</span></span></span>
        <span class="c-foot">{n} {esc(unit.lower())}s</span>
      </a>
      <div class="info">
        <div class="tags">{f'<span class="tag">{esc(purpose)}</span>' if purpose else ''}<span class="tag">{esc(look.title())} look</span></div>
        <h2><a href="{esc(href)}">{esc(title)}</a></h2>
        <p class="sub">{esc(plain(meta.get('subtitle')))}</p>
        <p class="stats">{esc(' · '.join(stats))}</p>
        <p class="stats soft">{esc(' · '.join(extra))}</p>
        <p class="by">Added by <a href="https://github.com/{esc(author)}">@{esc(author)}</a></p>
        <div class="actions">
          <a class="btn pri" href="{esc(href)}">Read online</a>
          <a class="btn" href="{esc(href)}index.html" download="{esc(file_name)}">Download ({size / 1024:.0f} KB)</a>
        </div>
      </div>
    </article>'''




def readme_table(items):
    rows = ['| Book | Subject | Purpose | Chapters | Read | Added by |', '|---|---|---|:---:|---|---|']
    for it in items:
        e, meta = it['entry'], it['book'].get('meta') or {}
        f = e['folder']
        cell = lambda s: str(s).replace('|', '\\|')
        rows.append('| **{}**<br>{} | {} | {} | {} | [Read online]({}books/{}/) · [HTML file]({}/blob/main/books/{}/index.html) | [@{}](https://github.com/{}) |'.format(
            cell(plain(meta.get('title') or f)), cell(short(meta.get('subtitle'))), cell(plain(meta.get('subject'))),
            PURPOSE.get(meta.get('purpose'), ''), len(it['book'].get('topics') or []), SITE, f, REPO, f, e.get('author'), e.get('author')))
    return '\n'.join(rows)


PAGE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Study library</title>
<meta name="description" content="Interactive study books, each one HTML file for phone and PC.">
<meta property="og:title" content="Study library">
<meta property="og:description" content="Interactive study books with examples, quizzes and flashcards. Read online or download one file.">
<meta property="og:type" content="website">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@700;800&family=Patrick+Hand&family=Cormorant+Garamond:wght@600&display=swap">
<style>
:root{--bg:#f5f6f8;--card:#fff;--ink:#16202a;--soft:#4f5d6b;--line:#dde2e8;--accent:#0f6e72;--tag:#eef1f4}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--ink:#e6edf3;--soft:#9aa7b4;--line:#2b333d;--accent:#4fc1c4;--tag:#212a34}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif}
a{color:inherit}
.wrap{max-width:1040px;margin:0 auto;padding:56px 24px 40px}
header h1{font:800 clamp(2rem,5vw,2.8rem)/1.1 "Plus Jakarta Sans",Inter,sans-serif;margin:0 0 12px;letter-spacing:-.02em}
header p{margin:0;color:var(--soft);max-width:640px}
.count{margin:36px 0 16px;font-size:.8rem;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--soft)}
.shelf{display:grid;gap:20px}
.book{display:grid;grid-template-columns:200px 1fr;gap:28px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:24px}
.info h2{margin:6px 0 6px;font-size:1.45rem;line-height:1.25}
.info h2 a{text-decoration:none}
.info h2 a:hover{text-decoration:underline}
.sub{margin:0 0 12px;color:var(--soft)}
.stats{margin:0;font-size:.92rem}
.stats.soft{color:var(--soft)}
.by{margin:8px 0 0;font-size:.85rem;color:var(--soft)}
header .actions{margin-top:20px}
.tags{display:flex;gap:6px;flex-wrap:wrap}
.tag{font-size:.75rem;font-weight:600;background:var(--tag);padding:3px 10px;border-radius:99px;color:var(--soft)}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
.btn{display:inline-block;padding:9px 16px;border-radius:9px;border:1px solid var(--line);text-decoration:none;font-weight:600;font-size:.92rem}
.btn:hover{border-color:var(--accent)}
.btn.pri{background:var(--accent);border-color:var(--accent);color:#fff}
@media (prefers-color-scheme:dark){.btn.pri{color:#06191a}}
.btn:focus-visible,.cover:focus-visible{outline:3px solid var(--accent);outline-offset:3px}

/* covers: each book's cover is drawn in the book's own look */
.cover{position:relative;display:flex;flex-direction:column;aspect-ratio:3/4;border-radius:6px 10px 10px 6px;overflow:hidden;text-decoration:none;
  box-shadow:inset 6px 0 0 rgba(0,0,0,.12),0 8px 22px rgba(0,0,0,.14);transition:transform .15s}
.cover:hover{transform:translateY(-3px)}
.c-kicker{font-size:.62rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
.c-title{flex:1;display:flex;align-items:center}
.c-foot{font-size:.68rem;opacity:.8}
.cover-modern{background:#fff;color:#16202a;padding:30px 18px 16px;border-top:10px solid #0f6e72}
.cover-modern .c-kicker{color:#0f6e72}
.cover-modern .c-title{font:800 1.35rem/1.15 "Plus Jakarta Sans",Inter,sans-serif}
.cover-notebook{color:#1d2a3a;padding:22px 16px 14px 30px;
  background:linear-gradient(90deg,transparent 21px,#f0a8a8 21px,#f0a8a8 23px,transparent 23px),
    linear-gradient(#dfe9f6 1px,transparent 1px) 0 0/14px 14px,linear-gradient(90deg,#dfe9f6 1px,#fff 1px) 0 0/14px 14px}
.cover-notebook .c-kicker{color:#c2410c}
.cover-notebook .c-title{font:1.6rem/1.15 "Patrick Hand",cursive}
.cover-notebook .c-title .hl{background:linear-gradient(transparent 55%,#ffe066 55%);box-decoration-break:clone;-webkit-box-decoration-break:clone}
.cover-library{background:radial-gradient(circle at 50% 30%,#1c2f57,#0b1630);color:#f3e6c4;padding:22px 18px 16px;text-align:center}
.cover-library::before{content:"";position:absolute;inset:9px;border:1px solid rgba(212,175,95,.55);border-radius:4px;pointer-events:none}
.cover-library .c-kicker{color:#d4af5f}
.cover-library .c-title{justify-content:center;font:600 1.55rem/1.15 "Cormorant Garamond",Georgia,serif}
.cover-library .c-foot{color:#d4af5f}

footer{margin-top:48px;padding-top:20px;border-top:1px solid var(--line);color:var(--soft);font-size:.88rem}
footer p{margin:4px 0}
@media (max-width:640px){
  .wrap{padding:36px 16px 32px}
  .book{grid-template-columns:1fr;padding:18px}
  .cover{width:58%;max-width:220px;margin:0 auto}
}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>Study library</h1>
  <p>Free, interactive study books with explanations at three levels, worked examples, quizzes and flashcards. Read one here, or download it: each book is a single HTML file you can keep or send to a friend. Anyone can add a book.</p>
  <div class="actions">
    <a class="btn" href="__REPO__/blob/main/CONTRIBUTING.md">Add a book</a>
    <a class="btn" href="__REPO__/issues/new?template=book-request.yml">Request a book</a>
  </div>
</header>
<p class="count">__COUNT__</p>
<main class="shelf">__CARDS__
</main>
<footer>
  <p>Books are made with <a href="__SKILL__">teach-me-everything</a>, a Claude skill, and added by the people named on each one. <a href="__REPO__">Source on GitHub</a>.</p>
  <p>The books are written with AI from the sources each one cites. They can contain mistakes, so check anything important against those sources, and <a href="__REPO__/issues/new?template=mistake.yml">report a mistake</a> if you find one.</p>
</footer>
</div>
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
            entry.update({k: about.get(k) for k in ('author', 'added')})
        except FileNotFoundError:
            entry['about_error'] = 'no about.json; add one with {"author": "your-github-username", "added": "YYYY-MM-DD"}'
        except ValueError as e:
            entry['about_error'] = f'about.json is not valid: {e}'
        entries.append(entry)
    items = [it for it in (check_book(e, errors, warnings) for e in entries) if it]
    items.sort(key=lambda it: plain((it['book'].get('meta') or {}).get('title')).lower())  # A to Z ...
    items.sort(key=lambda it: str(it['entry'].get('added') or ''), reverse=True)  # ... within each date, newest date first
    for w in warnings:
        print('WARN ', w)
    for e in errors:
        print('ERROR', e)
    if errors:
        sys.exit(f'{len(errors)} problem(s). See CONTRIBUTING.md.')
    if a.check:
        print(f'All {len(items)} book(s) look good.'); return
    n = len(items)
    page = (PAGE.replace('__CARDS__', ''.join(card(it) for it in items)).replace('__SKILL__', SKILL_URL)
                .replace('__REPO__', REPO).replace('__COUNT__', f'{n} book' + ('' if n == 1 else 's')))
    open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8', newline='\n').write(page)
    rp = os.path.join(HERE, 'README.md')
    readme = open(rp, encoding='utf-8').read()
    start, end = '<!-- BOOKS:START -->', '<!-- BOOKS:END -->'
    if start not in readme or end not in readme:
        sys.exit('README.md is missing the <!-- BOOKS:START --> and <!-- BOOKS:END --> markers')
    readme = readme[:readme.index(start) + len(start)] + '\n' + readme_table(items) + '\n' + readme[readme.index(end):]
    open(rp, 'w', encoding='utf-8', newline='\n').write(readme)
    print(f'Wrote index.html and the README table with {n} book(s).')


if __name__ == '__main__':
    main()
