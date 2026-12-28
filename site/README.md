<!-- SPDX-License-Identifier: MIT -->
# BloodScore website

Serve this directory at the root of a static HTTP server. The guides and downloads work without JavaScript. See [NOTICE](../NOTICE) for font licences.

From the repository root with Node 24, regenerate and verify the checked-in pages.

```sh
node site/build.mjs
node site/build.mjs --check
node site/check.mjs
```

Edit the launch poster in `index.html`. The generator owns its metadata from the title through the last tag before the first icon, the contents of `#download`, both benchmark charts and the `#guides` footer links. Keep site verification tags outside the managed head block.

Edit the release version, platform requirements, guide text and translations in `content.mjs`. Pair translations so each version links back to the other. Examples come from the notation and agent guides, the transcription skill and the original exercises under `pkg/`. Both sets of benchmark results come from the root README. Update that table and its measurement note after running `tools/bench.sh load` on the release build.

Before publishing, check the platform instructions against the actual packages. Run `node site/check.mjs RELEASE_DIR` with the folder containing the disk image, ZIP and two Linux archives. It checks that all four linked filenames exist and are nonempty. Confirm the matching GitHub release and its assets are public before going live.

The same page list produces the sitemap, crawler summary, page metadata and structured data. Commit generated files with their sources. When retiring a page, remove its old directory too. The link check compares the sitemap with the files on disk.
