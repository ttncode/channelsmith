# Release — reply lint catches bare-domain links

- `scripts/reply_lint.py`: a draft holding a bare domain (`doi.org/…`, `youtu.be/…`, `discord.gg/…`, `claude.ai`), any `word.letters/` path, an IPv4 address or an email address now fails the `link` rule. Full-width and ideographic dots, full-width letters and zero-width characters no longer hide a link. A long hyphen run no longer slows the check.
- Known false alarms, accepted: a missing space before a listed ending (`it.Be well`), `ASP.NET`, `Terminal.app`, "dot.com". Not caught: spaced or bracketed dots.
- An owner-approved FAQ answer may still hold a link.
