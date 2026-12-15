#!/usr/bin/env python3
"""Build index.html, the library's catalog page, from books.json.

Usage:  python build_catalog.py

books.json lists the books in the order they should appear:
  [ {"folder": "how-llms-work", "added": "2026-12-15"} ]

Each folder holds one book built with teach-me-everything, as index.html. Title, subtitle,
purpose, look and the counts are read from the book itself, so a new book needs only its
folder and one line in books.json.
"""
import html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_URL = 'https://github.com/atharva557/teach-me-everything'
PURPOSE = {'exam': 'Exam prep', 'course': 'Course', 'interest': 'For interest', 'work': 'For work'}
LOOKS = ('modern', 'notebook', 'library')


def esc(s):
    return html.escape(str(s or ''), quote=True)


def plain(s):
    """Strip the book markup (**bold**, *italic*, `code`, [[links]], $math$) for card text."""
    s = re.sub(r'\[\[([^\]|]+)\|([^\]]+)\]\]', r'\2', str(s or ''))
    s = re.sub(r'\[\[([^\]]+)\]\]', r'\1', s)
    return re.sub(r'[*_`$]', '', s)


def read_book(folder):
    path = os.path.join(HERE, folder, 'index.html')
    if not os.path.isfile(path):
        sys.exit(f'No book at {folder}/index.html')
    m = re.search(r'<script id="book-data" type="application/json">(.*?)</script>',
                  open(path, encoding='utf-8').read(), re.S)
    if not m:
        sys.exit(f'{folder}/index.html is not a teach-me-everything book (no book-data)')
    return json.loads(m.group(1)), os.path.getsize(path)


def card(entry):
    folder = entry['folder']
    book, size = read_book(folder)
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
      <a class="cover cover-{look}" href="{esc(folder)}/" aria-label="Open {esc(title)}">
        <span class="c-kicker">{esc(plain(meta.get('subject')))}</span>
        <span class="c-title"><span><span class="hl">{esc(title)}</span></span></span>
        <span class="c-foot">{n} {esc(unit.lower())}s</span>
      </a>
      <div class="info">
        <div class="tags">{f'<span class="tag">{esc(purpose)}</span>' if purpose else ''}<span class="tag">{esc(look.title())} look</span></div>
        <h2><a href="{esc(folder)}/">{esc(title)}</a></h2>
        <p class="sub">{esc(plain(meta.get('subtitle')))}</p>
        <p class="stats">{esc(' · '.join(stats))}</p>
        <p class="stats soft">{esc(' · '.join(extra))}</p>
        <div class="actions">
          <a class="btn pri" href="{esc(folder)}/">Read online</a>
          <a class="btn" href="{esc(folder)}/index.html" download="{esc(file_name)}">Download ({size / 1024:.0f} KB)</a>
        </div>
      </div>
    </article>'''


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
  <p>Interactive study books with explanations at three levels, worked examples, quizzes and flashcards. Read one here, or download it: each book is a single HTML file you can keep or send to a friend.</p>
</header>
<p class="count">__COUNT__</p>
<main class="shelf">__CARDS__
</main>
<footer>
  <p>Made with <a href="__SKILL__">teach-me-everything</a>, a Claude skill that writes these books.</p>
  <p>The books are written with AI from the sources each one cites. They can contain mistakes, so check anything important against those sources.</p>
</footer>
</div>
</body>
</html>
'''


def main():
    entries = json.load(open(os.path.join(HERE, 'books.json'), encoding='utf-8'))
    cards = ''.join(card(e) for e in entries)
    n = len(entries)
    out = (PAGE.replace('__CARDS__', cards).replace('__SKILL__', SKILL_URL)
               .replace('__COUNT__', f'{n} book' + ('' if n == 1 else 's')))
    open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print(f'Wrote index.html with {n} book(s).')


if __name__ == '__main__':
    main()
