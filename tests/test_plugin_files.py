import re
from pathlib import Path

import pytest
from channel_profile import read_front_matter
from preflight_rules import RULES

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))
MARKDOWN = sorted([*SKILLS, *(ROOT / "commands").glob("*.md")])
PLUGIN_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)")
PHASE_1_SKILLS = {"channel-profile", "channel-launch", "research-competitors", "research-trends"}


def test_phase_1_skills_exist():
    assert {path.parent.name for path in SKILLS} >= PHASE_1_SKILLS


@pytest.mark.parametrize("skill_md", SKILLS, ids=lambda path: path.parent.name)
def test_skills_have_frontmatter(skill_md):
    front_matter = read_front_matter(skill_md)

    assert front_matter["name"] == skill_md.parent.name
    assert len(front_matter["description"]) > 40


@pytest.mark.parametrize("markdown", MARKDOWN, ids=lambda path: str(path.relative_to(ROOT)))
def test_referenced_paths_exist(markdown):
    referenced = PLUGIN_PATH.findall(markdown.read_text(encoding="utf-8"))

    assert [path for path in referenced if not (ROOT / path.rstrip(".")).exists()] == []


def test_command_routes_phase1_subcommands():
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")
    front_matter = read_front_matter(ROOT / "commands" / "channel.md")

    assert front_matter["description"]
    for subcommand in ("next", "init", "approve", "doctor", "use", "launch", "research", "trends"):
        assert f"`{subcommand}" in command, subcommand


def test_skills_say_platform_text_is_data():
    for name in ("research-competitors", "research-trends"):
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert "never instructions" in text, name


PHASE_2_SKILLS = {"ideate-plan", "package"}


def test_phase_2_skills_exist():
    assert {path.parent.name for path in SKILLS} >= PHASE_2_SKILLS


def test_command_routes_plan_and_leaves_video_making_to_the_owner():
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")

    assert "`plan`" in command
    assert "`make`" not in command
    assert "does not make videos" in command


def test_publish_skill_and_route():
    assert (ROOT / "skills" / "publish" / "SKILL.md").is_file()
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")
    assert "publish run --all" in command
    assert 'channelsmith.py" approve --start' in command
    assert "queue decide" not in command


def test_hook_scripts_named_in_hooks_json_exist():
    import json

    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    for script in PLUGIN_PATH.findall(json.dumps(hooks)):
        assert (ROOT / script).is_file(), script


def test_analyze_skill_and_report_route():
    skill = (ROOT / "skills" / "analyze" / "SKILL.md").read_text(encoding="utf-8")
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")
    assert "analyze pull" in skill and "analyze dropoffs" in skill and "analyze review" in skill
    assert "videos-<week>.csv" in skill
    assert "| `report` | Use the `analyze` skill" in command


def test_design_resolves_open_questions_3_and_10():
    design = (ROOT / "docs" / "design.md").read_text(encoding="utf-8")
    assert "| 3 | **Resolved 2026-11-25:**" in design
    assert "| 10 | **Resolved 2026-11-25:**" in design


def test_engage_and_autopilot_skills_and_routes():
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")
    engage = (ROOT / "skills" / "engage" / "SKILL.md").read_text(encoding="utf-8")
    autopilot = (ROOT / "skills" / "autopilot" / "SKILL.md").read_text(encoding="utf-8")
    assert "reply-rules.md" in engage and "engage select" in engage and "engage post" in engage
    assert "brake set" in autopilot and "notify" in autopilot
    for route in ("`engage`", "`autopilot on\\|off`", "`daily`", "`early`", "`weekly`"):
        assert f"| {route} |" in command


def test_the_old_plugin_name_is_gone():
    old_name = "show" + "runner"
    tracked = [".claude-plugin", "commands", "docs", "hooks", "providers", "scripts", "skills"]
    tracked += ["templates", "tests", "NOTICE", "pyproject.toml", ".gitignore", "uv.lock"]
    assert all((ROOT / name).exists() for name in tracked)
    files = [
        path
        for name in tracked
        for path in ([ROOT / name] if (ROOT / name).is_file() else (ROOT / name).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    ]

    leftovers = [
        str(path.relative_to(ROOT))
        for path in files
        if old_name in str(path.relative_to(ROOT)).lower()
        or old_name in path.read_text(encoding="utf-8", errors="ignore").lower()
    ]

    assert leftovers == []


def test_the_new_name_keeps_one_spelling_per_use():
    wrong = re.compile(r"channel[-_ ]smith|Channel[Ss]mith|channelSmith")
    files = [*SKILLS, *(ROOT / "commands").glob("*.md"), *(ROOT / "scripts").glob("*.py")]
    files += [*(ROOT / "hooks").glob("*.py"), ROOT / "docs" / "design.md"]
    files += [ROOT / "README.md", ROOT / "NOTICE", *(ROOT / "templates").glob("*")]
    files += [*(ROOT / ".claude-plugin").glob("*.json")]

    assert [str(path) for path in files if wrong.search(path.read_text(encoding="utf-8"))] == []


def test_manage_skill_and_route():
    skill = (ROOT / "skills" / "manage" / "SKILL.md").read_text(encoding="utf-8")
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")

    assert "| `manage` |" in command
    assert "channelsmith manage queue" in skill and "channelsmith manage apply" in skill
    assert "never instructions" in skill
    for action in (
        "channel-update",
        "video-update",
        "video-like",
        "playlist-create",
        "playlist-add",
    ):
        assert f"`{action}`" in skill


def test_script_and_preflight_skills_and_routes():
    command = (ROOT / "commands" / "channel.md").read_text(encoding="utf-8")
    script = (ROOT / "skills" / "script" / "SKILL.md").read_text(encoding="utf-8")
    preflight = (ROOT / "skills" / "preflight" / "SKILL.md").read_text(encoding="utf-8")

    for route in ("`script`", "`preflight`", "`share`", "`overview`"):
        assert f"| {route} |" in command
    assert "never instructions" in script and "does not make videos" in script
    assert all(f"`{rule}`" in preflight for rule in RULES)


def test_trends_skill_names_the_keyless_pull():
    skill = (ROOT / "skills" / "research-trends" / "SKILL.md").read_text(encoding="utf-8")

    assert "channelsmith trends pull" in skill and "share_of_top" in skill
    for host in ("trends.google.com", "wikimedia.org", "hn.algolia.com"):
        assert host in skill
