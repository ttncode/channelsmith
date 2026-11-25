import re
from pathlib import Path

import pytest
from channel_profile import read_front_matter

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))
MARKDOWN = sorted([*SKILLS, *(ROOT / "commands").glob("*.md"), *(ROOT / "agents").glob("*.md")])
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
