<!-- SPDX-License-Identifier: MIT -->
# BloodScore website

Serve this directory at the root of a static HTTP server. The guides require no client scripts. The landing page retains the launch film and release notice form. See [NOTICE](../NOTICE) for font licences.

From the repository root with Node 24, regenerate and verify the checked-in pages.

```sh
node site/build.mjs
node site/build.mjs --check
node site/check.mjs
```

Edit the launch poster in `index.html`. The generator owns its metadata from the title through the last tag before the first icon, plus the footer paragraph with id `guides`. Keep any site verification tags outside that block.

Edit the guide introductions, steps, questions and translations in `content.mjs`. The build reads the release information and benchmark table from the root README, examples from the notation and agent guides, the transcription skill, and the original exercises under `pkg/`. Review source-only features and platform requirements at each release. Pair translations so each version links back to the other.

The same page list produces the sitemap, crawler summary, page metadata and structured data. Commit generated files with their sources. When retiring a page, remove its old directory too. The link check compares the sitemap with the files on disk.
