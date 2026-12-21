# Adding a book to the library

Thank you for sharing what you made. Adding a book takes about five minutes, and you can do all of it on the GitHub website without installing anything.

## 1. Make the book

Make it with [teach-me-everything](https://github.com/atharva557/teach-me-everything), the Claude skill these books are built with. You end up with one HTML file. Open it on your phone and your computer and read a chapter or two before you share it.

## 2. Prepare one folder

Make a folder named after the book: lowercase words joined by hyphens, like `operating-system-scheduling`. Put two files in it:

```
operating-system-scheduling/
  index.html     your book (rename the .html file to exactly index.html)
  about.json     who added it, and when
```

`about.json` contains just this, with your own GitHub username, today's date and the book's category:

```json
{
  "author": "your-github-username",
  "added": "2026-12-15",
  "category": "Computer science"
}
```

The library is a directory grouped by subject, so pick the one category that fits best, written exactly as here:

| Category | For example |
|---|---|
| `AI and machine learning` | LLMs, agents, neural networks, AI security |
| `Computer science` | programming, DBMS, operating systems, networks, Git |
| `Data and statistics` | statistics, data analysis, SQL for analysts |
| `Mathematics` | algebra, calculus, discrete maths |
| `Science and engineering` | physics, chemistry, biology, electronics, space |
| `Business, finance and economics` | personal finance, markets, accounting, economics |
| `History, society and culture` | history, civics, the Constitution, philosophy |
| `Languages and writing` | learning a language or a script, grammar, writing |
| `Other` | anything that doesn't fit above |

If none fits well, use `Other` and suggest a new category in your pull request.

You don't need to write a title or description: the library reads those from the book itself.

**Optional, but very helpful:** add a `source/` folder with the book's `book.json`, `topics/` and `widgets/`. Then anyone can fix a mistake or add a chapter and rebuild the book.

## 3. Upload it

1. Open the [`books` folder](https://github.com/atharva557/book-library/tree/main/books) on GitHub.
2. Click **Add file → Upload files**.
3. Drag your **whole folder** onto the page. GitHub keeps the folder name.
4. In the box at the bottom, write a short note such as "Add Operating System Scheduling", and click **Propose changes**, then **Create pull request**.

GitHub makes a copy of the library under your account and opens a pull request for you. If you know git, you can also fork the repo and push a branch as usual.

By adding a book, you agree to share it under the library's license, [CC BY 4.0](LICENSE): anyone may copy, share and adapt it, as long as they credit you.

## 4. The automatic check

A check runs on your pull request within a minute. If it shows a red ✗, click **Details** to see what to fix; the messages say what's wrong in plain words. The usual ones:

- The folder name has capitals or spaces.
- `about.json` is missing, the date isn't written like `2026-12-15`, or the category isn't one from the table.
- The file isn't named exactly `index.html`.

When everything passes and the book has been read through, it gets merged and appears on the [library page](https://atharva557.github.io/book-library/) within a few minutes. The catalog page and the table in the README update themselves.

## What makes a good book here

- **Something people would want to learn.** Any subject, any level: from exam topics to things you find interesting.
- **Read it first.** The books are written with AI, so read through them and fix what's wrong before sharing.
- **Cited sources.** Readers should be able to check every important fact.

## What can't be added

- **Material you don't have the right to share.** Don't turn a textbook, paid course or your college's lecture slides or notes into a book unless they are openly licensed. Write it from public sources instead, and cite them.
- **Personal information** about anyone: names, phone numbers, emails, roll numbers.
- **Harmful or misleading content**, or anything that isn't meant to teach.
- **Books that contact other websites.** A book may load only its fonts and the KaTeX math library. The check blocks scripts, iframes, forms or images from other sites and code that sends data elsewhere. That keeps every book on this site safe to open.
- **Files over 10 MB.**

## Fixing a mistake in a book

If the book has a `source/` folder, edit the source and rebuild the book with teach-me-everything, then open a pull request with both. If not, [report it](https://github.com/atharva557/book-library/issues/new?template=mistake.yml) saying which book, which chapter and what's wrong, and its author can fix it.

## For maintainers

`python build_catalog.py --check` runs the same check locally. After a merge, a GitHub Action runs `python build_catalog.py` and commits the updated `index.html` and README table, so contributors never need to.
