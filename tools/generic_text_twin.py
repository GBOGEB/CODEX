"""Generic twins of the requirement texts: same lines and markup, none of the wording.

The real texts are controlled and live in the private project repository. The files at
these paths keep every line number, list number, table column and link target, and the
trigger words the ingestion engine looks for. All other words come from a fixed list and
are chosen by position, not by the word they replace, so nothing can be decoded.

    python tools/generic_text_twin.py --check
    python tools/generic_text_twin.py --from <folder with the originals> --write

``--check`` needs no originals and runs in CI: it fails on any word that is not on the list.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AST, OUTLINE = "Input/Addendum_master.json", "book_md/master_outline.json"
MARKER = "GENERIC TWIN: synthetic text, not a source document"
WORDS = [
    "amber", "angle", "apple", "arrow", "autumn", "basket", "beacon", "birch", "blanket", "border", "bottle",
    "branch", "bridge", "bright", "bronze", "brush", "button", "candle", "canvas", "carpet", "castle", "cedar",
    "circle", "cloud", "clover", "copper", "corner", "cotton", "cradle", "crystal", "curtain", "dahlia", "desert",
    "diamond", "eagle", "early", "ember", "evening", "fabric", "falcon", "feather", "fiddle", "flame", "flower",
    "forest", "fountain", "garden", "gentle", "ginger", "golden", "granite", "grass", "guitar", "harbor", "harvest",
    "hazel", "hollow", "honey", "ivory", "jasmine", "kettle", "ladder", "lantern", "laurel", "lemon", "lily",
    "linen", "lotus", "maple", "marble", "meadow", "mellow", "melody", "mirror", "morning", "mosaic", "nectar",
    "olive", "orange", "orchard", "otter", "pebble", "pepper", "pigeon", "pillow", "planet", "pocket", "poppy",
    "purple", "quarry", "quiet", "rabbit", "raven", "ribbon", "river", "rocket", "saddle", "saffron", "scarlet",
    "shadow", "silver", "simple", "spring", "stone", "summer", "sunny", "teapot", "thistle", "timber", "tulip",
    "velvet", "village", "violet", "walnut", "willow", "winter", "wooden", "yellow",
]
TRIGGERS = {"shall", "must", "required"}
MARKUP = {"anchor", "mark", "underline", "unnumbered", "media", "generic", "png", "https", "example", "org", "x", "html"}

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
PREFIX = re.compile(r"^(\s*(?:>\s*)*(?:(?:[-*+]|\d{1,4}[.)]|\(?(?:[a-zA-Z]|[ivxIVX]{1,5})[.)]|#{1,6})\s+)?)(.*)$", re.DOTALL)
RULE = re.compile(r"^[-=+:|\s]*$")
ATOM = re.compile(
    r"<!--.*?-->|\{[^{}]*#[^{}]*\}|\{\.[^{}]*\}|\{(?:width|height)=[^{}]*\}|\]\([^()\s]*(?:\([^()]*\)[^()\s]*)*\)"
    r"|<https?://[^>]*>|https?://[^\s)>\]]+",
    re.DOTALL,
)


class TwinError(RuntimeError):
    """A twin does not match its original."""


class Twinner:
    def __init__(self, seed: int = 2026) -> None:
        self.seed, self.anchors, self.seen = seed, {}, {}
        self.math = False

    def pick(self, source: str) -> random.Random:
        """Equal text gives equal output; the choice depends on first appearance only."""
        ordinal = self.seen.setdefault(source, len(self.seen))
        return random.Random(self.seed * 1_000_003 + ordinal)  # nosec B311 - word choice, not security

    def anchor(self, name: str) -> str:
        return self.anchors.setdefault(name, f"id-{len(self.anchors) + 1}") if name else ""

    def target(self, url: str) -> str:
        if url.startswith("#"):
            return "#" + self.anchor(url[1:])
        return "https://example.org" if "://" in url or url.startswith("mailto:") else "media/generic.png"

    def words(self, text: str, pick: random.Random, fit: bool = False) -> str:
        """Replace every word; with ``fit`` none gets longer, so table columns hold."""
        def swap(match: re.Match[str]) -> str:
            word = match.group(0)
            if word.lower() in TRIGGERS:
                return word
            if any(ch.isdigit() for ch in word):
                return "X"
            return pick.choice([w for w in WORDS if len(w) <= len(word)] or ["x"]) if fit else pick.choice(WORDS)
        return WORD.sub(swap, text.replace("_", " "))

    def atom(self, text: str) -> str:
        if text.startswith("<!--"):
            return "<!-- -->"
        if text.startswith("]("):
            return f"]({self.target(text[2:-1])})"
        if text.startswith("<"):
            return "<https://example.org>"
        if text.startswith("http"):
            return "https://example.org"
        ids = re.search(r"#([^\s}]+)", text)
        classes = [c for c in re.findall(r"\.([\w-]+)", text) if c in MARKUP and "width=" not in text]
        parts = ([f"#{self.anchor(ids.group(1))}"] if ids else []) + [f".{c}" for c in classes]
        return "{" + " ".join(parts) + "}" if parts else ""

    def inline(self, text: str, pick: random.Random, fit: bool = False) -> str:
        out, position = [], 0
        for match in ATOM.finditer(text):
            out += [self._prose(text[position:match.start()], pick, fit), self.atom(match.group(0))]
            position = match.end()
        return "".join(out + [self._prose(text[position:], pick, fit)])

    def _prose(self, text: str, pick: random.Random, fit: bool = False) -> str:
        """Prose, with every formula reduced to x; a formula may span lines."""
        out = []
        for part in re.split(r"(\$\$|(?<!\\)\$)", text):
            if part in ("$", "$$"):
                self.math = not self.math
                out.append(part)
            else:
                out.append(("x" if part.strip() else part) if self.math else self.words(part, pick, fit))
        return "".join(out)

    def cell(self, text: str, pick: random.Random, width: int | None) -> str:
        """One table cell; with a width, it keeps its column."""
        if re.fullmatch(r"\d{1,4}[.)]", text):  # a row number
            return text
        prefix, rest = PREFIX.match(text).groups()
        if width is None:
            return prefix + self.inline(rest, pick)
        new = prefix + self.inline(rest, pick, fit=True)
        return new.ljust(width) if len(new) <= width else "x".ljust(width)

    def line(self, source: str) -> str:
        if RULE.match(source):
            return source
        if self.math and "$" not in source:
            return "x"
        prefix, rest = PREFIX.match(source).groups()
        pick = self.pick(rest)
        if not re.search(r"\||\S\s{2,}\S", rest):
            return prefix + self.inline(rest, pick)
        parts = re.split(r"(\||\s{2,})", rest)
        last = max((i for i, p in enumerate(parts) if p.strip() and p != "|"), default=-1)
        closes = "|" in parts[last + 1:]
        return prefix + "".join(
            p if p == "|" or not p.strip() else self.cell(p, pick, None if i == last and not closes else len(p))
            for i, p in enumerate(parts))

    def markdown(self, text: str) -> str:
        self.math = False
        lines = text.split("\n")
        twins = [self.line(line) for line in lines]
        first = next((i for i, line in enumerate(lines) if WORD.search(line) and not RULE.match(line)), None)
        if first is None:
            return "\n".join(twins)
        if first and not lines[0].strip():
            twins[0] = f"<!-- {MARKER} -->"
        else:
            prefix = PREFIX.match(lines[first]).group(1)
            anchors = "".join(re.findall(r"\{[^{}]*#[^{}]*\}", twins[first]))
            twins[first] = prefix + MARKER + (" []" + anchors if anchors else "")
        return "\n".join(twins)

    def ast(self, node: Any) -> Any:
        """The same document as pandoc JSON: every block and inline stays, the strings go."""
        if isinstance(node, list):
            return [self.ast(item) for item in node]
        if not isinstance(node, dict):
            return node
        kind, content = node.get("t"), node.get("c")
        if kind == "Str":
            return {"t": kind, "c": self.words(content, self.pick(f"ast-{len(self.seen)}"))}
        if kind == "Math":
            return {"t": kind, "c": [content[0], "x"]}
        if kind in ("Code", "CodeBlock"):
            return {"t": kind, "c": [self.attr(content[0]), "x"]}
        if kind in ("RawInline", "RawBlock"):
            return {"t": kind, "c": [content[0], ""]}
        if kind in ("Link", "Image"):
            return {"t": kind, "c": [self.attr(content[0]), self.ast(content[1]), [self.target(content[2][0]), ""]]}
        if kind in ("Span", "Div"):
            return {"t": kind, "c": [self.attr(content[0]), self.ast(content[1])]}
        if kind == "Header":
            return {"t": kind, "c": [content[0], self.attr(content[1]), self.ast(content[2])]}
        if kind == "Table":
            return {"t": kind, "c": self._table(content)}
        return {key: self.ast(value) for key, value in node.items()}

    def _table(self, content: list) -> list:
        def rows(items: list) -> list:
            return [[self.attr(row[0]), [[self.attr(c[0]), c[1], c[2], c[3], self.ast(c[4])] for c in row[1]]]
                    for row in items]
        attr, caption, columns, head, bodies, foot = content
        return [self.attr(attr), self.ast(caption), columns, [self.attr(head[0]), rows(head[1])],
                [[self.attr(b[0]), b[1], rows(b[2]), rows(b[3])] for b in bodies], [self.attr(foot[0]), rows(foot[1])]]

    def attr(self, attr: list) -> list:
        return [self.anchor(attr[0]), [c for c in attr[1] if c in MARKUP], []]

    def outline(self, rows: list[dict]) -> list[dict]:
        out = []
        for row in rows:
            title = self.words(row["title"], self.pick(row["title"]))
            out.append({**row, "anchor": self.anchor(row["anchor"]), "title": title,
                        "label": f"{row['number']} {title}".strip()})
        return out


def twin_paths(root: Path) -> list[str]:
    """Every path that must hold a twin, never a real text."""
    chapters = sorted(p.relative_to(root).as_posix() for p in (root / "book_md").glob("*.md"))
    return ["Input/Addendum_master.md", "Book_Master.md", *chapters, OUTLINE, AST]


def build(originals: Path, root: Path) -> dict[str, str]:
    twinner, out = Twinner(), {}
    for name in twin_paths(root):
        source = originals / name
        if not source.is_file():
            if (root / name).read_text(encoding="utf-8").strip():
                raise TwinError(f"{name}: no original found")
            continue
        text = source.read_text(encoding="utf-8")
        if name == AST:
            tree = twinner.ast(json.loads(text))
            tree["meta"] = {"title": {"t": "MetaString", "c": MARKER}}
            out[name] = json.dumps(tree, ensure_ascii=False, separators=(",", ":")) + "\n"
        elif name == OUTLINE:
            out[name] = json.dumps(twinner.outline(json.loads(text)), indent=2, ensure_ascii=False) + "\n"
        else:
            out[name] = twinner.markdown(text)
            if out[name].count("\n") != text.count("\n"):
                raise TwinError(f"{name}: the line count changed")
    return out


def _strings(node: Any, key: str = "") -> list[str]:
    if isinstance(node, dict):
        return [s for k, v in node.items() if k not in ("t", "pandoc-api-version") for s in _strings(v, k)]
    if isinstance(node, list):
        return [s for item in node for s in _strings(item, key)]
    return [node] if isinstance(node, str) else []


def foreign_words(name: str, text: str) -> list[str]:
    """Words that a twin may not hold."""
    if name.endswith(".json"):
        text = "\n".join(_strings(json.loads(text)))
    allowed = {*WORDS, *TRIGGERS, *MARKUP}
    text = re.sub(r"\bid-\d+\b", " ", text.replace(MARKER, " "))
    text = re.sub(r"(\||\s{2})\s*(?:\d{1,4}|[a-zA-Z]|[ivxIVX]{1,5})[.)](?=\s|$)", r"\1", text)  # list markers in cells
    numbering = re.compile(r"\d|\b(?:[a-z]|[ivx]{1,5})\b")
    found = set()
    for line in text.split("\n"):
        prefix, rest = PREFIX.match(line).groups()
        if name.endswith(".json"):
            rest = re.sub(r"^(?:I\.)?\d*(?:\.\d+)*(?=\s|$)", " ", line)
        elif not numbering.search(prefix.lower()):
            rest = prefix + rest
        found |= {w for w in WORD.findall(rest.replace("_", " ")) if w.lower() not in allowed}
    return sorted(found)


def problems(root: Path = ROOT) -> list[str]:
    out = []
    for name in twin_paths(root):
        if not (root / name).is_file():
            out.append(f"{name}: missing")
            continue
        text = (root / name).read_text(encoding="utf-8")
        words = foreign_words(name, text)
        if words:
            out.append(f"{name}: {len(words)} word(s) not on the generic list; real text belongs in the private repository")
        if text.strip() and name != OUTLINE and MARKER not in text:
            out.append(f"{name}: the generic twin marker is missing")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check the tracked twins; needs no originals")
    parser.add_argument("--from", dest="originals", type=Path, help="folder with the originals")
    parser.add_argument("--write", action="store_true", help="replace the tracked twins")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    if args.originals:
        stale = []
        for name, text in build(args.originals, args.root).items():
            if (args.root / name).read_text(encoding="utf-8") != text:
                stale.append(name)
                if args.write:
                    (args.root / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"GENERIC_TEXTS={'WRITTEN' if args.write else 'STALE' if stale else 'CURRENT'} changed={len(stale)}")
        if stale and not args.write:
            return 1
    found = problems(args.root)
    print("\n".join(found) or "GENERIC_TEXTS_CHECK=PASS")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
