import pytest
from ideas import add_idea, list_ideas, set_status


def add(channel_dir, title="Why trees talk"):
    return add_idea(
        channel_dir,
        title=title,
        pillar="hub",
        format="short",
        target_date="2026-12-01",
        source="gaps.md",
    )


def test_add_and_list(tmp_path):
    idea = add(tmp_path)

    assert idea["id"] == "2026-12-01-why-trees-talk"
    assert idea["status"] == "proposed"
    assert list_ideas(tmp_path) == [idea]
    assert (tmp_path / "ideas" / "backlog.yaml").is_file()


def test_duplicate_id_gets_suffix(tmp_path):
    add(tmp_path)

    assert add(tmp_path)["id"] == "2026-12-01-why-trees-talk-2"


def test_status_filter_and_update(tmp_path):
    first = add(tmp_path)
    add(tmp_path, title="Second")

    set_status(tmp_path, first["id"], "approved")

    assert [idea["id"] for idea in list_ideas(tmp_path, status="approved")] == [first["id"]]


def test_unknown_status_rejected(tmp_path):
    idea = add(tmp_path)

    with pytest.raises(ValueError, match="status"):
        set_status(tmp_path, idea["id"], "viral")


def test_unknown_idea_rejected(tmp_path):
    with pytest.raises(LookupError, match="nope"):
        set_status(tmp_path, "nope", "approved")


def test_bad_format_rejected(tmp_path):
    with pytest.raises(ValueError, match="format"):
        add_idea(
            tmp_path, title="x", pillar="hub", format="reel", target_date="2026-12-01", source=""
        )


def test_bad_target_date_rejected(tmp_path):
    with pytest.raises(ValueError, match="target_date"):
        add_idea(
            tmp_path, title="x", pillar="hub", format="short", target_date="../../x", source=""
        )


def test_bad_pillar_rejected(tmp_path):
    with pytest.raises(ValueError, match="pillar"):
        add_idea(
            tmp_path,
            title="x",
            pillar="random",
            format="short",
            target_date="2026-12-01",
            source="",
        )


def test_backlog_must_be_a_list(tmp_path):
    (tmp_path / "ideas").mkdir()
    (tmp_path / "ideas" / "backlog.yaml").write_text("ideas: []\n", encoding="utf-8")

    with pytest.raises(ValueError, match="list"):
        list_ideas(tmp_path)


def test_ready_marks_the_owners_video_in_place_and_produced_is_gone(tmp_path):
    idea = add_idea(
        tmp_path, title="Trees", pillar="Hub", format="short", target_date="2026-12-01", source="s"
    )

    assert set_status(tmp_path, idea["id"], "ready")["status"] == "ready"
    with pytest.raises(ValueError, match="status"):
        set_status(tmp_path, idea["id"], "produced")


def test_vietnamese_titles_keep_their_letters_in_the_id(tmp_path):
    assert add(tmp_path, title="Đêm khuya lắng nghe")["id"].endswith("dem-khuya-lang-nghe")
