<!-- SPDX-License-Identifier: MIT -->
# Security Policy

## Reporting a vulnerability

Report vulnerabilities privately through
[GitHub Security Advisories](https://github.com/benclmnt/BloodScore/security/advisories/new). Do not open a public issue.
Include:

- The BloodScore version (`bscore --version`) or commit.
- Your macOS version and Mac model.
- The smallest file or steps that reproduce the issue, and what an attacker could do with it.

We will acknowledge the report, work on a fix and coordinate disclosure with you. Security fixes apply only to the latest
release.

## Scope

- **Opening untrusted files:** any score or supported input file (`.mscz`, `.mscx`, MusicXML, MIDI, Guitar Pro, Capella,
  MEI, MNX and the other formats BloodScore reads) that causes memory corruption, unintended code execution, unauthorised
  file reads or writes, or an indefinite hang.
- **Saving and exporting:** any behaviour that causes BloodScore to overwrite or damage a file other than the target file.
- **Distribution artefacts:** the `.app` bundle, the `.dmg` image and the `bscore` command.

Releases are currently ad-hoc signed and not notarised. Download BloodScore only from this repository's Releases page or
bloodscore.org.
