"""The public requirement texts are generic twins, and a twin keeps everything the engines use."""
import json

import pytest

from federation_runtime.engines.qplant_contractual_ingestion import extract_requirements
from tools import generic_text_twin as gt

SOURCE = """**7 Zebrafinch scope** []{#zebrafinch-scope .anchor}

1.  The Contractor shall supply 450 zebrafinch valves at 18 bar,
    see [Marmalade table](#marmalade) and <https://zebrafinch.example>.

2.  Informational zebrafinch note.

3.  It must reach $T_{zebrafinch} = 4.5$ K.

  ---------------------------------------
  Zebrafinch      Value   **Marmalade**
  ------------- --------- ---------------
  Marmalade        450    1. Zebrafinch

  ---------------------------------------

+------------+---------------+
| Zebrafinch | **Marmalade** |
+============+===============+
| 1.         | QRB required  |
+------------+---------------+

![Zebrafinch](media/zebrafinch.png){width="5in" height="3in"}
"""
AST = {"pandoc-api-version": [1, 23], "meta": {}, "blocks": [
    {"t": "Header", "c": [1, ["zebrafinch", ["mark", "secret"], [["k", "v"]]], [{"t": "Str", "c": "Zebrafinch"}]]},
    {"t": "Para", "c": [
        {"t": "Str", "c": "shall"}, {"t": "Space"}, {"t": "Str", "c": "450"},
        {"t": "Math", "c": [{"t": "InlineMath"}, "zebrafinch"]},
        {"t": "Code", "c": [["", [], []], "zebrafinch"]}, {"t": "RawInline", "c": ["html", "zebrafinch"]},
        {"t": "Span", "c": [["marmalade", [], []], []]},
        {"t": "Link", "c": [["", [], []], [{"t": "Str", "c": "Marmalade"}], ["#zebrafinch", "zebrafinch"]]}]},
    {"t": "Table", "c": [
        ["", [], []], [None, []], [[{"t": "AlignLeft"}, {"t": "ColWidthDefault"}]], [["", [], []], []],
        [[["", [], []], 0, [], [[["", [], []], [[["", [], []], {"t": "AlignDefault"}, 1, 1,
                                                 [{"t": "Plain", "c": [{"t": "Str", "c": "Zebrafinch"}]}]]]]]]],
        [["", [], []], []]]},
]}
OUTLINE = [{"anchor": "zebrafinch", "label": "7.1 Zebrafinch", "number": "7.1", "title": "Zebrafinch",
            "level": 2, "line": 5}]


@pytest.fixture
def repo(tmp_path):
    originals, root = tmp_path / "originals", tmp_path / "root"
    for base in (originals, root):
        (base / "book_md").mkdir(parents=True)
        (base / "Input").mkdir()
        for name in ("Input/Addendum_master.md", "Book_Master.md", "book_md/1_scope.md"):
            (base / name).write_text(SOURCE, encoding="utf-8")
        (base / gt.AST).write_text(json.dumps(AST), encoding="utf-8")
        (base / gt.OUTLINE).write_text(json.dumps(OUTLINE), encoding="utf-8")
    return originals, root


def test_tracked_texts_are_twins():
    assert gt.problems() == []


def test_real_text_is_refused_and_a_twin_passes(repo, capsys):
    originals, root = repo
    assert gt.main(["--check", "--root", str(root)]) == 1
    assert "not on the generic list" in capsys.readouterr().out
    assert gt.main(["--from", str(originals), "--root", str(root)]) == 1
    assert gt.main(["--from", str(originals), "--write", "--root", str(root)]) == 0
    assert gt.main(["--from", str(originals), "--root", str(root)]) == 0
    for path in root.rglob("*.*"):
        text = path.read_text(encoding="utf-8").lower()
        assert not [w for w in ("zebrafinch", "marmalade", "contractor", "valve", "450", "qrb", "secret") if w in text]


def test_the_ingestion_engine_sees_the_same_requirements(repo):
    originals, root = repo
    gt.main(["--from", str(originals), "--write", "--root", str(root)])
    before, after = (extract_requirements(base / "Book_Master.md") for base in repo)
    key = [(r["id"], r["source_line"], r["source_requirement_number"]) for r in before]
    assert key == [(r["id"], r["source_line"], r["source_requirement_number"]) for r in after] and len(key) == 2
    assert {r["baseline_lock"] for r in after} == {"generic_twin_not_contractual"}


def test_lines_tables_and_links_keep_their_shape():
    twin = gt.Twinner().markdown(SOURCE).split("\n")
    source = SOURCE.split("\n")
    assert len(twin) == len(source) and gt.MARKER in twin[0] and "{#id-1 .anchor}" in twin[0]
    for old, new in zip(source, twin):
        if old.startswith(("|", "+")):
            assert [i for i, c in enumerate(old) if c in "|+"] == [i for i, c in enumerate(new) if c in "|+"]
            assert old.count("**") == new.count("**")
    assert "](#id-2)" in twin[3] and "required" in "\n".join(twin) and "$x$" in "\n".join(twin)


def test_the_marker_never_replaces_a_requirement(tmp_path):
    path = tmp_path / "twin.md"
    for source, line in (("1. The system shall work.\n", 1), ("| a | b |\n\n2.  It must run.\n", 3)):
        path.write_text(gt.Twinner().markdown(source), encoding="utf-8")
        assert gt.MARKER in path.read_text(encoding="utf-8")
        assert [r["source_line"] for r in extract_requirements(path)] == [line]


def test_a_missing_original_or_twin_is_reported(repo):
    originals, root = repo
    (originals / "Book_Master.md").unlink()
    with pytest.raises(gt.TwinError, match="no original"):
        gt.build(originals, root)
    (root / "Book_Master.md").unlink()
    assert "Book_Master.md: missing" in gt.problems(root)


def test_a_word_is_not_always_replaced_by_the_same_word():
    twinner = gt.Twinner()
    assert len({twinner.line("zebrafinch " + "tail " * n).split()[0] for n in range(1, 40)}) > 10
