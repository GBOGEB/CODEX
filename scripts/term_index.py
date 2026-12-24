"""One place to look up a CODEX term, and a guard against defining it twice.

  python scripts/term_index.py find DoV     who owns a term and what it means
  python scripts/term_index.py build        write docs/reference/TERMS.md
  python scripts/term_index.py check        fail on undecided duplicates, dead links or a stale page

The glossaries stay the owners. federation/mesh/TERM_DECISIONS_v1.yaml sets their order and records
the decisions. A glossary entry that another file owns carries ``see: <path>#<TERM>`` and no definition.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = "federation/mesh/TERM_DECISIONS_v1.yaml"
PAGE = "docs/reference/TERMS.md"
GLOBAL = "federation/mesh/GLOBAL_GLOSSARY_v1.yaml"
SUMMARY = 240


@dataclass(frozen=True)
class Entry:
    name: str
    path: str
    text: str = ""
    see: str = ""
    kind: str = "term"
    aliases: tuple[str, ...] = ()


def key(name: str) -> str:
    """Spelling-insensitive form: ``Federation Bridge``, ``federation-bridge`` and ``FEDERATION_BRIDGE`` are one term."""
    return re.sub(r"[^a-z0-9*]+", "_", name.lower()).strip("_")


def _text(node: dict[str, Any]) -> str:
    expansion = str(node.get("expansion") or "").strip()
    body = " ".join(str(node.get("definition") or node.get("meaning") or "").split())
    if expansion and expansion.lower() not in body.lower():
        return f"{expansion}. {body}".strip()
    return body or expansion


def _entries(node: Any, source: dict[str, Any], name: str = "") -> Iterator[Entry]:
    kind = source.get("kind", "term")
    if isinstance(node, dict):
        if any(k in node for k in ("definition", "meaning", "expansion", "see")):
            own = str(node.get("term") or node.get("phrase") or name)
            aliases = tuple(str(a) for a in node.get("aliases") or ())
            see = str(node.get("see") or "")
            pointer = see and not (node.get("definition") or node.get("meaning"))
            text = (
                "" if pointer else _text(node)
            )  # an owner's expansion may stay next to 'see'
            yield Entry(own, source["path"], text, see, kind, aliases)
            return
        for child, value in node.items():
            if child in source.get("plain_sections", ()):
                sub = "verb" if "verb" in child.lower() else "phrase"
                for word, text in value.items():
                    yield Entry(str(word), source["path"], str(text), kind=sub)
            else:
                yield from _entries(value, source, str(child))
    elif isinstance(node, list):
        for value in node:
            yield from _entries(value, source, name)


def load(root: Path = ROOT) -> tuple[dict[str, Any], list[Entry]]:
    decisions = yaml.safe_load((root / DECISIONS).read_text(encoding="utf-8"))
    entries: list[Entry] = []
    for source in decisions["sources"]:
        data = yaml.safe_load((root / source["path"]).read_text(encoding="utf-8"))
        entries.extend(_entries(data, source))
    return decisions, entries


def problems(decisions: dict[str, Any], entries: list[Entry]) -> list[str]:
    found: list[str] = []
    defined: dict[tuple[str, str], list[Entry]] = defaultdict(list)
    by_file: dict[tuple[str, str], Entry] = {}
    for e in entries:
        if e.see and e.text:
            found.append(f"{e.path}: {e.name} has both 'see' and a definition")
        if not e.see:
            defined[(e.kind, key(e.name))].append(e)
            if e.kind == "term":
                by_file.setdefault((e.path, key(e.name)), e)

    mirrors = {
        (path, key(name))
        for path, names in (decisions.get("mirrors") or {}).items()
        for name in names
    }
    for path, name in sorted(mirrors - set(by_file)):
        found.append(f"{DECISIONS}: mirror {name} is not defined in {path}")
    two = {key(k): v for k, v in (decisions.get("two_meanings") or {}).items()}

    for (kind, name), group in sorted(defined.items()):
        owner = group[0]
        real = []
        for e in group:
            if kind == "term" and (e.path, name) in mirrors and e is not owner:
                if e.text != owner.text:
                    found.append(
                        f"{e.path}: {e.name} must repeat {owner.path} word for word"
                    )
            else:
                real.append(e)
        decided = set(two.get(name, ())) if kind == "term" else set()
        if len(real) > 1 and {e.path for e in real} != decided:
            where = ", ".join(e.path for e in real)
            found.append(
                f"{owner.name} is defined {len(real)} times ({where}); keep one and use 'see'"
            )
        if decided and len(real) < 2:
            found.append(f"{DECISIONS}: two_meanings.{name} is no longer needed")
    for name in sorted(set(two) - {n for k, n in defined if k == "term"}):
        found.append(f"{DECISIONS}: two_meanings.{name} is not a known term")

    for e in entries:
        if e.see:
            path, _, target = e.see.partition("#")
            if (path, key(target)) not in by_file:
                found.append(
                    f"{e.path}: {e.name} points to {e.see}, which does not exist"
                )
    return found


def retired_in_use(decisions: dict[str, Any], root: Path = ROOT) -> list[str]:
    """Retired expansions in tracked text files. The decision file and the page list them on purpose."""
    found: list[str] = []
    for name, item in (decisions.get("owner_decisions") or {}).items():
        for phrase in item.get("retired") or ():
            hits = subprocess.run(
                ["git", "grep", "-ilwF", phrase, "--", "*.md", "*.yaml", "*.yml"],
                cwd=root,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if hits.returncode > 1:
                raise RuntimeError(f"git grep failed: {hits.stderr.strip()}")
            for path in hits.stdout.splitlines():
                if path not in (DECISIONS, PAGE):
                    found.append(
                        f"{path}: '{phrase}' is retired; {name} means {item['means']}"
                    )
    return found


def _rules(root: Path) -> dict[str, str]:
    data = yaml.safe_load((root / GLOBAL).read_text(encoding="utf-8"))
    return {k: v["rule"] for k, v in (data.get("namespace_rules") or {}).items()}


def _cell(text: str) -> str:
    text = " ".join(text.split())
    if len(text) > SUMMARY:
        text = text[:SUMMARY].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
    return text.replace("|", "\\|").replace("<", "&lt;")


def _link(path: str) -> str:
    return f"[{Path(path).name}]({'../' * PAGE.count('/')}{path})"


def render(decisions: dict[str, Any], entries: list[Entry], root: Path = ROOT) -> str:
    mirrors = {
        (p, key(n)) for p, ns in (decisions.get("mirrors") or {}).items() for n in ns
    }
    two = {key(k): v for k, v in (decisions.get("two_meanings") or {}).items()}
    out = [
        "# Terms",
        "",
        "<!-- Generated by scripts/term_index.py build. Edit the owning glossary, not this page. -->",
        "",
        "Look up a word here, or run `python scripts/term_index.py find <word>`.",
        "Each term has one owner file; follow the link for the full entry.",
        "",
        "## Settled by the owner",
        "",
        "| Term | Means | Do not write |",
        "|---|---|---|",
    ]
    for name, item in decisions["owner_decisions"].items():
        old = "<br>".join(_cell(s) for s in item["replaces"])
        out.append(f"| {name} | {_cell(item['means'])} | {old} |")
    if decisions["needs_owner_decision"]:
        out += [
            "",
            "## Not agreed yet",
            "",
            "The repositories use these differently. The advice is a proposal until the owner accepts it.",
            "",
            "| Term | Seen as | Proposed |",
            "|---|---|---|",
        ]
    for name, item in decisions["needs_owner_decision"].items():
        seen = "<br>".join(_cell(s) for s in item["seen_as"])
        out.append(f"| {name} | {seen} | {_cell(item['recommend'])} |")
    out += [
        "",
        "## Say which one you mean",
        "",
        "| Term | Rule |",
        "|---|---|",
    ]
    rows = {k: _cell(v) for k, v in _rules(root).items()}
    for name, meanings in two.items():
        rows[name] = "Either " + ", or ".join(_cell(m) for m in meanings.values()) + "."
    out += [f"| {k} | {v} |" for k, v in sorted(rows.items(), key=lambda r: key(r[0]))]

    titles = {
        "term": "Terms A to Z",
        "action": "Action codes",
        "verb": "Verbs",
        "phrase": "Set phrases",
    }
    for kind, title in titles.items():
        out += ["", f"## {title}", "", "| Term | Meaning | Owner |", "|---|---|---|"]
        for e in sorted(entries, key=lambda e: (key(e.name), e.path)):
            if e.kind != kind or e.see:
                continue
            owner = next(
                o
                for o in entries
                if o.kind == kind and not o.see and key(o.name) == key(e.name)
            )
            if (e.path, key(e.name)) in mirrors and e is not owner:
                continue
            also = f"<br>Also: {_cell(', '.join(e.aliases))}" if e.aliases else ""
            out.append(f"| {_cell(e.name)} | {_cell(e.text)}{also} | {_link(e.path)} |")
    return "\n".join(out) + "\n"


def find(
    word: str, decisions: dict[str, Any], entries: list[Entry], root: Path = ROOT
) -> list[str]:
    want = key(word)
    lines: list[str] = []
    for name, item in decisions["needs_owner_decision"].items():
        if key(name) == want:
            lines += [
                f"{name}: NOT AGREED YET",
                *(f"  seen as: {s}" for s in item["seen_as"]),
            ]
            lines.append(f"  proposed: {item['recommend']}")
    for name, rule in _rules(root).items():
        if key(name) == want:
            lines.append(f"{name}: {rule}")
    owners = {(e.path, key(e.name)): e for e in entries if not e.see}
    shown: set[tuple[str, str, str]] = set()
    for e in entries:
        if want != key(e.name) and want not in {key(a) for a in e.aliases}:
            continue
        if e.see:
            path, _, target = e.see.partition("#")
            e = owners.get((path, key(target)), e)
        if (e.kind, key(e.name), e.text) in shown:
            continue
        shown.add((e.kind, key(e.name), e.text))
        lines += [f"{e.name} [{e.kind}]", f"  {e.text}", f"  owner: {e.path}"]
    if not lines:
        near = sorted({e.name for e in entries if want and want in key(e.name)})[:8]
        lines = [f"No term '{word}'." + (f" Close: {', '.join(near)}" if near else "")]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    sub.add_parser("check")
    sub.add_parser("find").add_argument("word", nargs="+")
    args = parser.parse_args(argv)
    decisions, entries = load()
    if args.command == "find":
        lines = find(" ".join(args.word), decisions, entries)
        print("\n".join(lines).encode("ascii", "replace").decode())
        return int(lines[0].startswith("No term"))
    bad = problems(decisions, entries) + retired_in_use(decisions)
    page = ROOT / PAGE
    if args.command == "build" and not bad:
        page.write_text(render(decisions, entries), encoding="utf-8", newline="\n")
    elif args.command == "check" and not bad:
        current = page.read_text(encoding="utf-8") if page.is_file() else ""
        if current != render(decisions, entries):
            bad.append(
                f"{PAGE} is out of date; run: python scripts/term_index.py build"
            )
    for line in bad:
        print("TERM: " + line.encode("ascii", "replace").decode(), file=sys.stderr)
    if not bad:
        own = {(e.kind, key(e.name)) for e in entries if not e.see}
        print(f"terms ok: {len(own)} terms in {len(decisions['sources'])} glossaries")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
