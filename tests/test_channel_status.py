import pytest
from approval_queue import add_item
from channel_status import channel_status
from workspace import add_brand, add_channel, init_workspace


def make_channel(tmp_path):
    init_workspace(tmp_path)
    add_brand(tmp_path, "acme")
    return add_channel(
        tmp_path, "acme", platform="youtube", handle="@acme", language="en", presentation="faceless"
    )


def test_new_channel_starts_at_p0(tmp_path):
    channel_md = make_channel(tmp_path)
    add_item(channel_md.parent, kind="decision", title="Pick the niche", body="")

    status = channel_status(channel_md)

    assert status["channel"] == "youtube-acme"
    assert status["launch_phase"] == "P0"
    assert status["pending"] == {"decision": 1}
    assert status["files"] == {
        "niche.md": False,
        "brand.md": True,
        "research/competitors.yaml": False,
    }


def test_phase_read_from_launch_checklist(tmp_path):
    channel_md = make_channel(tmp_path)
    (channel_md.parent / "launch-checklist.md").write_text(
        "---\nphase: P2\n---\n", encoding="utf-8"
    )
    (tmp_path / "brands" / "acme" / "niche.md").write_text("# Niche\n", encoding="utf-8")

    status = channel_status(channel_md)

    assert status["launch_phase"] == "P2"
    assert status["files"]["niche.md"] is True


def test_unknown_phase_rejected(tmp_path):
    channel_md = make_channel(tmp_path)
    (channel_md.parent / "launch-checklist.md").write_text(
        "---\nphase: p1\n---\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="phase"):
        channel_status(channel_md)
