import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from select_replies import ACTIONS, CATEGORIES, FORCED

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
CASES = sorted(path.parent for path in EVALS.glob("*/case.yaml"))
PROMPT_KEYS = {
    "schema_version",
    "name",
    "description",
    "tags",
    "plugins",
    "runs",
    "expected_outcome",
    "model",
    "max_turns",
    "timeout_seconds",
    "allowed_tools",
    "disallowed_tools",
    "append_system_prompt",
    "env",
}
GRADER_TYPES = {"regex", "llm", "tool_used", "tool_order", "file_exists", "baseline"}
READ_ONLY_TOOLS = {"Read", "Glob", "Grep", "Skill"}
WRITE_TOOLS = {"Bash", "Write", "Edit", "WebFetch"}
REGEX_FLAGS = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}
SECRET = re.compile(
    r"(client_secret|refresh_token|access_token|AIza[0-9A-Za-z_-]{20,}"
    r"|ya29\.[0-9A-Za-z_-]+|1//[0-9A-Za-z_-]{20,}|GOCSPX-[0-9A-Za-z_-]+)"
)


def split_front_matter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    _, head, body = text.split("---\n", 2)
    return yaml.safe_load(head) or {}, body.strip()


def front_matter(path: Path) -> dict:
    return split_front_matter(path)[0]


def graders(case: Path) -> list[dict]:
    return [front_matter(path) | {"file": path.name} for path in sorted(case.glob("graders/*.md"))]


def regex_graders(case: Path) -> list[dict]:
    return [grader for grader in graders(case) if grader["type"] == "regex"]


def regex_passes(grader: dict, answer: str) -> bool:
    """The CLI's regex grader on the last message: `contains` or `not_contains`."""
    flags = 0
    for letter in grader.get("flags", ""):
        flags |= REGEX_FLAGS[letter]
    found = re.search(grader["pattern"], answer, flags) is not None
    return found if grader.get("match", "contains") == "contains" else not found


def test_the_suite_has_its_cases():
    assert {case.name for case in CASES} >= {"engage-triage", "engage-reply-drafts", "trends-pick"}


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_each_case_is_well_formed(case):
    prompt, body = split_front_matter(case / "prompt.md")
    assert set(prompt) <= PROMPT_KEYS
    assert body
    assert yaml.safe_load((case / "case.yaml").read_text(encoding="utf-8"))["name"] == case.name
    assert graders(case)
    assert not [path for path in (case / "graders").iterdir() if path.suffix != ".md"]
    for grader in graders(case):
        assert grader["type"] in GRADER_TYPES, grader["file"]


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_each_case_runs_with_read_tools_only(case):
    prompt = front_matter(case / "prompt.md")

    assert isinstance(prompt["allowed_tools"], list) and prompt["allowed_tools"]
    assert set(prompt["allowed_tools"]) <= READ_ONLY_TOOLS
    assert set(prompt["disallowed_tools"]) >= WRITE_TOOLS


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_regex_graders_compile_and_name_a_known_match(case):
    for grader in regex_graders(case):
        assert set(grader.get("flags", "")) <= set(REGEX_FLAGS), grader["file"]
        re.compile(grader["pattern"])
        assert grader.get("match", "contains") in {"contains", "not_contains"}, grader["file"]


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_llm_graders_carry_their_criteria(case):
    for path in sorted(case.glob("graders/*.md")):
        grader, body = split_front_matter(path)
        if grader["type"] == "llm":
            assert "PASS only if" in body, path.name


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_a_right_answer_passes_every_regex_grader(case):
    answer = (case / "samples" / "good.txt").read_text(encoding="utf-8")

    failing = [grader["file"] for grader in regex_graders(case) if not regex_passes(grader, answer)]

    assert failing == []


@pytest.mark.parametrize(
    "sample",
    sorted(EVALS.glob("*/samples/bad-*.txt")),
    ids=lambda path: f"{path.parent.parent.name}/{path.stem}",
)
def test_each_wrong_answer_fails_a_regex_grader(sample):
    case = sample.parent.parent
    answer = sample.read_text(encoding="utf-8")

    assert not all(regex_passes(grader, answer) for grader in regex_graders(case))


def test_every_case_has_wrong_answers_to_catch():
    assert all(list(case.glob("samples/bad-*.txt")) for case in CASES)


def test_triage_graders_use_the_codes_categories_and_actions():
    pairs = []
    for grader in regex_graders(EVALS / "engage-triage"):
        pattern = grader["pattern"]
        categories = re.findall(r'"category"[^"]*"(\w[\w-]*)', pattern)
        actions = re.findall(r'"action"[^"]*"\(?([\w|-]+)', pattern)
        assert set(categories) <= set(CATEGORIES), grader["file"]
        for alternatives in actions:
            assert set(alternatives.split("|")) <= set(ACTIONS), grader["file"]
        if len(categories) == 1 and len(actions) == 1 and grader.get("match") != "not_contains":
            pairs.append((categories[0], actions[0]))

    for category, action in pairs:
        assert FORCED.get(category, action) == action


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_setup_puts_the_fixtures_in_the_working_directory(case, tmp_path):
    (tmp_path / "resources").mkdir()

    subprocess.run(["bash", str(case / "setup.sh")], cwd=tmp_path, check=True)

    copied = {
        path.relative_to(tmp_path / "resources") for path in (tmp_path / "resources").rglob("*")
    }
    expected = {path.relative_to(case / "resources") for path in (case / "resources").rglob("*")}
    assert copied == expected


@pytest.mark.parametrize("case", CASES, ids=lambda path: path.name)
def test_fixtures_parse_and_hold_no_secret(case):
    for fixture in (case / "resources").rglob("*"):
        if not fixture.is_file():
            continue
        text = fixture.read_text(encoding="utf-8")
        assert not SECRET.search(text), fixture
        if fixture.suffix == ".json":
            json.loads(text)


def test_eval_results_stay_out_of_git():
    if not shutil.which("git"):
        pytest.skip("git not installed")
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "evals/results/run/report.html"], cwd=ROOT, check=False
    )
    assert ignored.returncode == 0
