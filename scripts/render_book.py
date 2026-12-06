"""Render the project's Book III Markdown tables as a standalone reading copy."""
import argparse
import re
from html import escape
from itertools import groupby
from pathlib import Path

BOOK = Path(__file__).resolve().parents[1] / "books" / "03"
FACSIMILE = "https://upload.wikimedia.org/wikipedia/commons/a/aa/Pachymeres_I_1835.pdf"
INLINE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)|\*\*(.+?)\*\*|\*([^*]+)\*")


def inline(source, chapters):
    def replace(match):
        label, url, strong, emphasis = match.groups()
        if url is not None:
            if url in chapters:
                url = "#" + chapters[url]
            elif not url.startswith("https://"):
                raise ValueError(f"Unresolved reference {url!r}")
            return f'<a href="{escape(url, quote=True)}">{inline(label, chapters)}</a>'
        tag = "strong" if strong else "em"
        return f"<{tag}>{escape(strong or emphasis)}</{tag}>"

    parts = []
    start = 0
    for match in INLINE.finditer(source):
        parts.extend((escape(source[start:match.start()]), replace(match)))
        start = match.end()
    return "".join(parts) + escape(source[start:])


def block_type(line):
    for prefix in ("## ", "# ", "|", "- "):
        if line.startswith(prefix):
            return prefix
    return "paragraph" if line else "blank"


def blocks(source, chapters, is_chapter):
    for kind, group in groupby(source.splitlines(), block_type):
        lines = list(group)
        if kind == "blank":
            continue
        if kind == "|":
            cells = [line.strip("|").split("|") for line in lines]
            header, separator, *body = cells
            if len(header) != len(separator) or not all(re.fullmatch(r"\s*-+\s*", s) for s in separator):
                raise ValueError("Invalid Markdown table separator")
            yield '<div class="scroll"><table><thead><tr>'
            for cell in header:
                yield '<th scope="col">' + inline(cell.strip(), chapters) + "</th>"
            yield "</tr></thead><tbody>"
            for row in body:
                if len(row) != len(header):
                    raise ValueError(f"Wrong number of cells: {row[0]}")
                yield "<tr>"
                if is_chapter:
                    reference = row[0].strip()
                    page = int(reference.split(".", 1)[0])
                    # The scan contains two copies of printed pages 218 and 219.
                    image = page + (10 if page < 220 else 12)
                    row[0] = f"[{reference}]({FACSIMILE}#page={image})"
                for i, cell in enumerate(row):
                    lang = ' lang="grc"' if is_chapter and i == 1 else ""
                    yield f"<td{lang}>" + inline(cell.strip(), chapters) + "</td>"
                yield "</tr>"
            yield "</tbody></table></div>"
        elif kind == "- ":
            yield "<ul>"
            for line in lines:
                yield "<li>" + inline(line[2:], chapters) + "</li>"
            yield "</ul>"
        elif kind in ("# ", "## "):
            level = len(kind.strip()) + int(is_chapter)
            for line in lines:
                yield f"<h{level}>" + inline(line[len(kind):], chapters) + f"</h{level}>"
        else:
            yield "<p>" + inline(" ".join(lines), chapters) + "</p>"


def render():
    index = (BOOK / "README.md").read_text(encoding="utf-8")
    names = re.findall(r"^\| III\.\d+ .*?\]\((\d+\.md)\)", index, re.M)
    if not names or len(set(names)) != len(names) or set(names) != {p.name for p in BOOK.glob("[0-9]*.md")}:
        raise ValueError("Index and chapter files disagree")
    chapters = {name: "chapter-" + name[:-3] for name in names}
    yield """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pachymeres in English · Book III</title><style>
body{max-width:86rem;margin:auto;padding:1rem;color:#27251f;background:#fffdf8;font:1.05rem/1.55 Georgia,serif}
h1,h2,h3{line-height:1.2}a{color:#20527a}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}
td,th{padding:.55em .8em;border-bottom:1px solid #ccc;text-align:left;vertical-align:top}
section td:nth-child(2),section td:nth-child(3){width:45%;min-width:13em}
section{margin-top:3rem}li{margin-bottom:.45em}
@media print{body{max-width:none}.scroll{overflow:visible}section{break-before:page}}
</style></head><body><main><nav id="contents" aria-label="Book III contents">"""
    yield from blocks(index, chapters, False)
    yield "</nav>"
    for name, anchor in chapters.items():
        yield f'<section id="{anchor}">'
        yield from blocks((BOOK / name).read_text(encoding="utf-8"), chapters, True)
        yield '<p><a href="#contents">Return to contents</a></p></section>'
    yield "</main></body></html>"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="destination HTML file")
    args = parser.parse_args()
    args.output.write_text("\n".join(render()) + "\n", encoding="utf-8")
