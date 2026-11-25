"""What `/channel next` reads: launch phase, pending queue and the launch files (design §5.1)."""

from collections import Counter
from pathlib import Path

from approval_queue import list_pending
from channel_profile import read_front_matter

LAUNCH_PHASES = ("P0", "P1", "P2", "P3", "P4", "P5")
LAUNCH_CHECKLIST = "launch-checklist.md"


def channel_status(channel_md: Path) -> dict:
    """The channel's id, launch phase (default P0), pending items by kind and launch files."""
    channel_dir = channel_md.parent
    brand_dir = channel_dir.parents[1]
    return {
        "channel": channel_dir.name,
        "launch_phase": launch_phase(channel_dir),
        "pending": dict(Counter(item["kind"] for item in list_pending([channel_dir]))),
        "files": {
            "niche.md": (brand_dir / "niche.md").is_file(),
            "brand.md": (brand_dir / "brand.md").is_file(),
            "research/competitors.yaml": (channel_dir / "research" / "competitors.yaml").is_file(),
        },
    }


def launch_phase(channel_dir: Path) -> str:
    """The `phase` in launch-checklist.md, P0 when absent. Raises ValueError for an unknown one."""
    checklist = channel_dir / LAUNCH_CHECKLIST
    if not checklist.is_file():
        return LAUNCH_PHASES[0]
    phase = read_front_matter(checklist).get("phase", LAUNCH_PHASES[0])
    if phase not in LAUNCH_PHASES:
        raise ValueError(f"{checklist}: phase must be one of {list(LAUNCH_PHASES)}, got {phase!r}")
    return phase
