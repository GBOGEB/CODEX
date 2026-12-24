"""The CODEX glossaries have one owner per term, and the lookup page matches them (#1283)."""

from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import term_index


@pytest.fixture(scope="module")
def loaded():
    return term_index.load()


def test_repository_glossaries_are_clean_and_page_is_current(capsys):
    assert term_index.main(["check"]) == 0, capsys.readouterr().err


def _with(entries, **values):
    defaults = {"name": "NEW", "path": "PIPELINE/GLOSSARY.yaml", "text": "x"}
    return [*entries, term_index.Entry(**{**defaults, **values})]


def test_second_definition_is_rejected(loaded):
    decisions, entries = loaded
    bad = term_index.problems(decisions, _with(entries, name="receipt"))
    assert len(bad) == 1 and "RECEIPT is defined 2 times" in bad[0]


def test_spelling_does_not_hide_a_duplicate(loaded):
    decisions, entries = loaded
    bad = term_index.problems(decisions, _with(entries, name="Exact-Head"))
    assert len(bad) == 1 and "EXACT_HEAD" in bad[0]


def test_action_codes_do_not_clash_with_terms(loaded):
    _, entries = loaded
    kinds = {e.kind for e in entries if term_index.key(e.name) == "receipt"}
    assert kinds == {"term", "action"}


def test_dead_pointer_is_rejected(loaded):
    decisions, entries = loaded
    broken = _with(entries, text="", see="PIPELINE/GLOSSARY.yaml#nowhere")
    assert "does not exist" in term_index.problems(decisions, broken)[0]


def test_pointer_with_its_own_definition_is_rejected(loaded):
    decisions, entries = loaded
    both = _with(entries, see="PIPELINE/GLOSSARY.yaml#tuple")
    assert "both 'see' and a definition" in term_index.problems(decisions, both)[0]


def test_changed_mirror_is_rejected(loaded):
    decisions, entries = loaded
    changed = [
        (
            term_index.Entry(e.name, e.path, "something else")
            if e.path.startswith("KEB/") and e.name == "KEB"
            else e
        )
        for e in entries
    ]
    assert "word for word" in term_index.problems(decisions, changed)[0]


def test_unneeded_decision_is_rejected(loaded):
    decisions, entries = copy.deepcopy(loaded)
    decisions["two_meanings"]["tuple"] = {"PIPELINE/GLOSSARY.yaml": "one", "x": "two"}
    assert any("no longer needed" in p for p in term_index.problems(decisions, entries))


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("knowledge exchange bridge", "KEB [term]"),
        ("FPC", "FIRST_PASS_CLOSURE [term]"),
        ("dov", "Definition of Verification"),
        ("DOW", "Data Orchestration Workflow"),
        ("3P*", "Retired for new text"),
        ("REX", "Return of Experience"),
        ("CI", "Confidence Interval"),
        ("no such word", "No term"),
    ],
)
def test_find(loaded, word, expected):
    assert expected in "\n".join(term_index.find(word, *loaded))


def test_open_question_is_shown_as_not_agreed(loaded):
    decisions, entries = copy.deepcopy(loaded)
    decisions["needs_owner_decision"] = {
        "ZZZ": {"seen_as": ["one", "two"], "recommend": "one", "why": "x"}
    }
    assert "ZZZ: NOT AGREED YET" in term_index.find("zzz", decisions, entries)
    assert "## Not agreed yet" in term_index.render(decisions, entries)


def test_retired_expansion_is_found_and_a_similar_phrase_is_not(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "bad.md").write_text("DOW (devour of words)\n", encoding="utf-8")
    (tmp_path / "good.md").write_text(
        "The design of workflows. DOW (Data Orchestration Workflow)\n", encoding="utf-8"
    )
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    decisions, _ = term_index.load()
    found = term_index.retired_in_use(decisions, tmp_path)
    assert len(found) == 1 and found[0].startswith(
        "bad.md: 'Devour of Words' is retired"
    )
