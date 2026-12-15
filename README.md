# Study library

Interactive study books, each one a single HTML file that works on a phone or a PC.

**Browse the library: https://atharva557.github.io/book-library/**

| Book | Read | For |
|---|---|---|
| How Large Language Models Work | [Read online](https://atharva557.github.io/book-library/how-llms-work/) | Interest |

Every book has explanations at three levels (Simple, Detailed, ELI5), worked examples, interactives, quizzes and flashcards. Progress is saved in your own browser. To keep a book or send it to someone, use **Download** on the library page: you get one `.html` file that opens in any browser.

The books are made with [teach-me-everything](https://github.com/atharva557/teach-me-everything), a Claude skill. They are written with AI from the sources each book cites, so they can contain mistakes. Check anything important against those sources.

## Adding a book

1. Copy the book's folder in, with its built `index.html`: `my-book/index.html`.
2. Add a line to `books.json`: `{"folder": "my-book", "added": "YYYY-MM-DD"}`.
3. Run `python build_catalog.py`. It reads the title, purpose, look and counts from the book itself and rewrites `index.html`.
4. Add the book to the table above, then commit and push. GitHub Pages updates in a minute or two.
