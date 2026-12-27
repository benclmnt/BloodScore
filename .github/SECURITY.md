<!-- SPDX-License-Identifier: MIT -->
# Security Policy

## Report a vulnerability

Report it privately through [GitHub Security Advisories](https://github.com/benclmnt/BloodScore/security/advisories/new).
Please don't open a public issue. Include:

- The BloodScore version (`bscore --version`) or commit.
- Your macOS version and Mac.
- The smallest file or steps that show the problem, and what an attacker could do with it.

We'll acknowledge your report, work on a fix and agree with you when to make it public. Only the latest release gets fixes.

## What's in scope

- **Opening untrusted files:** a score or other file (`.mscz`, `.mscx`, MusicXML, MIDI, Guitar Pro, Capella, MEI, MNX and
  the other formats BloodScore reads) that makes BloodScore crash in a way that corrupts memory, run code, read or write
  files it shouldn't, or hang without end.
- **Saving and exporting:** anything that makes BloodScore overwrite or damage a file other than the one being saved.
- **The app and its download:** the `.app`, the `.dmg` and the `bscore` command.

Releases are currently ad-hoc signed, not notarized: download BloodScore only from this repository's Releases page or
bloodscore.org.
