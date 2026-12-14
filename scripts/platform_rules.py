"""What each platform accepts: `platforms/<platform>.yaml`, dated, with its sources."""

from datetime import date, timedelta
from functools import cache
from pathlib import Path

import yaml

PLATFORMS_DIR = Path(__file__).resolve().parent.parent / "platforms"
COMMON = "common"
RECHECK_AFTER = timedelta(days=31)


@cache
def platform_rules(name: str) -> dict:
    """`{verified, sources, limits, checks}`. Raises LookupError for a platform with no file."""
    path = PLATFORMS_DIR / f"{name}.yaml"
    if not path.is_file():
        raise LookupError(f"no rules for platform {name!r} in {PLATFORMS_DIR}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def rules_to_recheck(platforms: set[str], today: date) -> list[dict]:
    """Platforms whose rules nobody compared with the official pages for a month."""
    return [
        {
            "platform": name,
            "verified": rules["verified"].isoformat(),
            "sources": rules.get("sources", []),
        }
        for name in sorted(platforms)
        if (PLATFORMS_DIR / f"{name}.yaml").is_file()
        for rules in [platform_rules(name)]
        if today - rules["verified"] > RECHECK_AFTER
    ]
