# Preparing a signed BloodScore update

The draft workflow builds three native packages and a standalone Linux Flatpak. It prints the Flatpak digest separately. Keep the bundle and its digest out of the three-package signing and rehearsal directories. The release owner adds signed installation inventories to the Windows ZIP and Linux tarball and signs the final manifest offline. The build job has only the public key. Keep all signing and publication outside that job. Studio asks about daily checks before contacting the release feed. Manual checks are available from Help.

## Build identity

Set the release number once with `tools/version.sh 0.1.3` in the release checkout before building any packages. Commit the version and both package files together. For the next release use `0.1.4`. The CLI, Studio, launcher and draft workflow read the release identity from `pkg/update/identity.blood`. Confirm that the tag and public key in the draft summary match the release owner's records.

```sh
set -eu
tag=v$(tools/version.sh)
public=$(tools/version.sh --public-key)
printf '%s\n' "$tag" "$public"
```

The delivery policy in `pkg/update/identity.blood` applies to both production and rehearsal builds. Windows and Linux can install in place from a certified installation. An unpackaged build can only show the release page. macOS and Flatpak always use that notice and accept no installation or restart commands. Update a standalone Flatpak by installing the newer bundle with Flatpak. Verify each native restart and rollback before publication.

## Moving from 0.1.2 to 0.1.3

The published 0.1.2 has no update identity. Its Linux tarball has no installation certificate and its Windows ZIP contains the original programs at the root. **Install 0.1.3 manually.** Close Studio and the CLI, keep the entire old folder as a backup and unpack the new release into a fresh folder. Use the old path for the new folder to keep existing shortcuts and Open With registration. Check the backup for scores before removing it. On macOS use the disk image. Only a release shipped with update checks enabled can offer a subsequent release.

For a 0.1.3 candidate, select `rehearse-upgrade` when dispatching the Windows and Linux workflows. If the checkout still says 0.1.2 the runner sets 0.1.3 for this test build only. These runs never upload a package. Each checks the published archive against its pinned hash. The runner seals a temporary copy of the candidate with the public fixture. On Linux the tarball includes the installation certificate. On Windows the ZIP contains the tested launchers, selector and versioned application. The CLI and Studio open a score saved by 0.1.2 before the switch, after the manual install and after rollback. The test compares the score bytes, metadata and entire old folder, including an extra project inside it. On the disposable hosted Windows runner the original Open With registration must still point to the same Studio path for all three file types. The separate process test holds the installation lock while launching both entry points during an interrupted switch.

To repeat the fixture run on a disposable native host, start with a clean 0.1.3 checkout, the published archive in `published` and the freshly built archive in `out`. On Linux run `xvfb-run -a tools/test-update.sh --manual`. On Windows start with an empty `out` directory. In a Git Bash developer shell run `tools/test-update-desktop.sh --windows-package`, `tools/test-update.sh --desktop out/tested-launcher` and `tools/test-update.sh --manual` in order. The first command builds both applications in a disposable checkout with the same public test identity as the launcher and the installation proof. Keep the adjacent `.zip.fixture` file with the ZIP. The builder records the version, public key and archive digest there. The Windows rehearsal checks all three before sealing. A production Studio executable will refuse the test proof. Never publish the resulting ZIP. Keep the resulting `out/installed.sha256` from each host. The script requires a fresh output path.

Repeat with the exact reviewed candidate after any signing or repackaging. Put the original 0.1.2 archive in `published` and the candidate in `final`. Pass the reviewed candidate SHA-256 in lowercase. Use a disposable account with the reference checkout. On Linux run under Xvfb.

```sh
xvfb-run -a tools/test-update-manual.sh published final "$digest"
```

On Windows use Git Bash. Local runs leave the registry alone. On Apple Silicon put both disk images in their respective directories. The script mounts each image read-only, checks the bundle version and signature and copies the app into the temporary installation. It leaves Applications alone.

```sh
tools/test-update-manual.sh published final "$digest"
```

The manual upgrade exercises the packaged applications. The signed restart tests below use disposable builds. Neither proves an automatic update from the published 0.1.2.

## Rehearse the release builds before a draft exists

Run **Rehearse desktop updates** on the reviewed 0.1.2 or 0.1.3 checkout. The workflow has read access to repository contents. It creates no release or tag and needs no signing secrets. It builds 0.1.3 and 0.1.4 from the same commit using the release packaging scripts. The two version numbers exist only on the runners.

The independent `published-windows` job downloads the public 0.1.2 and 0.1.3 ZIPs and checks their pinned SHA-256 values before extraction. It runs the manual upgrade and rollback with the published launcher. This job can finish even if a disposable build fails.

The Windows and Linux build jobs test each extracted package, check the CLI version and record the archive digest on the build host. The one-day rehearsal artifacts include the original ZIPs, tarballs and checksum files. The 0.1.3 jobs also check the manual upgrade from published 0.1.2 and run the separate disposable desktop tests, including restart and rollback. After a successful rollback, each 0.1.3 runner records the SHA-256 of the sealed archive it installed in `installed.sha256`. The sealed copies stay in the temporary workspaces. The Windows job also saves the launcher it exercised and its SHA-256. The Mac job checks those bytes and uses that same Windows launcher for both ZIPs.

The Mac job runs the isolated process, notice and loopback HTTPS tests. It also opens a saved project before the manual upgrade from the published 0.1.2 disk image, in the 0.1.3 candidate and after rollback. It builds both disk images and supplies the native packages and recorded digests to `tools/test-update-release.sh`. The `--installed` check requires both sealed 0.1.3 archives to match the bytes exercised on the native runners. Look for confirmation of both native installations, verification of both releases, a restored selection and rejection of the changed inventory. The signed copies use the public test fixture and stay in temporary storage. Never publish any rehearsal artifact.

This checks the packaging process. Repeat the offline rehearsal below with the actual reviewed release files before publication.

## Rehearsal

Use a disposable macOS machine. Build the tool from a reviewed checkout with Blood 0.0.25. Copy the three reviewed packages to a directory named `packages` and the three checksum lines from the draft summary to `SHA256SUMS`. Use bare filenames. The verifier accepts both the space before a filename from `shasum -a 256` and the binary marker `*` from Git Bash. Each package must appear exactly once. Review the build and release contents independently before trusting these hashes.

```sh
blood build --frozen updatesign.main -o out/updatesign
tools/test-update-release.sh out/updatesign packages SHA256SUMS "$tag"
```

For a release pair, put each draft’s three packages and checksum file in its own directory. Cache the pinned test dependencies with `(cd tools/update/https && blood pkg fetch)` before going offline. Leave loopback available. Test the two packages for each platform together before publishing the second draft.

```sh
tools/test-update-release.sh out/updatesign \
  draft-3 draft-3/SHA256SUMS v0.1.3 \
  draft-4 draft-4/SHA256SUMS v0.1.4
```

For the same test with a native launcher, run `tools/test-update.sh --desktop tested-launcher` in a disposable Windows developer shell with Git Bash. The directory must be new. Copy that directory to the Mac and insert `--tested-launcher tested-launcher` before `out/updatesign` in the rehearsal command. For the 0.1.3 migration check, concatenate the two `installed.sha256` files in Windows, Linux order and put `--installed FILE` before `--tested-launcher`. A missing file or a checksum mismatch stops the rehearsal.

Both drafts use the same launcher bytes and the public fixture key. The second gets a higher test serial. The test rejects the reverse order before writing any installation. It starts a temporary HTTPS server on 127.0.0.1 and seeds the update cache with the first signed record. The client discovers the second release, follows local redirects and checks the signature and both installation inventories. For each of the Windows and Linux archives, it pauses after the first MiB, closes the file, resumes at the next byte and checks the final hash. The server rejects skipped or repeated ranges. The Mac disk image stays out of the download test.

The rehearsal then stages the second Windows payload beside the first, interrupts the switch and verifies that both launchers select the previous version again. On macOS it verifies both Linux trees in the positions used for exchange. The separate desktop rehearsal runs the programs in a disposable installation.

Without `--tested-launcher` the script compiles the Windows entry point to intermediate code and puts a **Mac test executable** under each Windows entry point. Never distribute this ZIP. The test checks that the original packages cannot be signed, seals both installation inventories, verifies the final release with the fixture key, checks that the production key rejects it and stages both archives. It requires the wrong launcher digest to fail at sealing and signing, compares both launcher copies through a second ZIP extractor and checks that a changed inventory fails verification. It removes its temporary directory. It never runs the packaged programs, contacts GitHub or publishes anything.

To check the actual signed drafts together, put each complete set of eight files in a separate directory. Use the reviewed public key and a new destination in a private test area. The command reads no signing key. On Linux it also exchanges the staged Linux folders and recovers the previous tree. On Windows it checks only the Windows switch.

```sh
updatesign upgrade previous final "$public" "$new_directory"
```

To repeat the staging check with a single signed draft, use a new directory.

```sh
updatesign rehearse final final "$public" "$new_directory"
```

The command checks the detached signature before opening either archive. It compares every file with its signed inventory in memory, writes a fresh tree and checks the files again on disk. Windows stages only its ZIP. A POSIX host can stage both packages. The ZIP stages under its full inventory digest. Inside that folder the launcher resolves both programs using a separate digest for the selected application. The rehearsal takes the normal launcher lock, which can leave a lock file in the staging area. The Linux folder is named `other`, as in the exchange rehearsal. An existing destination stops the check. On a failed write, inspect the disposable directory before removing it. This command never switches versions.

The readers accept the current release formats. The Windows ZIP contains DOS regular files with implicit directories. The draft starts with the flat layout from `tools/app-windows.ps1`. The GNU tarball has one versioned root, explicit directories, and regular files with modes 0644 or 0755. GNU long names are supported. Keep paths portable ASCII, with no Windows device names, short-name aliases or case collisions. The limits are 512 MiB each for the download and total file contents, 256 MiB per file, 16,384 entries and 32 nested directories. The Mac disk image remains a manual download.

## Release owner

Keep the existing private key on an offline signing machine outside all repositories and CI. The owner supplies the absolute path to the seed file as `"$seed_file"` on that machine only. The file must be readable only by the owner. Never put the seed itself on a command line. Use the same pinned public key throughout.

1. After final packaging and any platform signing, test the exact binaries and confirm the version, architecture and supported operating systems. Choose a positive serial higher than every previous signed release. Record it in the release log. Choose one to three plain-text changes, each up to 320 UTF-8 bytes. Use a tag like `v0.1.3` and three-component minimum OS versions in Mac, Windows, Linux order.
2. On a Mac without the key, prepare the records in a new directory. This step accepts only trusted release products. It checks all three hashes before opening any package, mounts the DMG read-only and extracts the ZIP and tarball into private temporary directories. The Mac inventory covers the app bundle only. POSIX inventories include modes. Windows inventories use zero in the mode field. The expanded size is the sum of regular file lengths.

```sh
reviewed=$(tools/prepare-update.sh out/updatesign packages SHA256SUMS records "$tag" "$serial" \
  "$mac_min" "$windows_min" "$linux_min" "$first_change" "$second_change")
printf '%s\n' "$reviewed"
```

3. For the first release, download the `windows-launcher` artifact from the same Draft release run and extract `launcher.exe`. Record the Windows job summary's SHA-256 for the executable. The artifact stays separate from the four draft downloads. The launcher reads the pinned public key at build time. To build it locally instead, use the reviewed checkout in a Windows x64 developer shell with Git Bash and the workflow's toolchain.

```sh
set -euo pipefail
blood pkg fetch
tools/test-update.sh --launcher launcher.exe
sha256sum launcher.exe
```

Review the native executable and record that digest separately as `launcher_hash`. Both entry points use this file. Keep and reuse the **exact launcher bytes** on subsequent releases. A fresh build can have a different digest and prevent in-place updates. On the offline Mac compare the copied file with the recorded hash.

```sh
printf '%s  launcher.exe\n' "$launcher_hash" | shasum -a 256 -c -
```

4. Review `records/update-v1.json` including all package and inventory hashes, version, serial, platform requirements and changes. Keep the preparation step’s manifest SHA-256 separately as `reviewed`. Copy the packages and records to the offline signing machine. Use its trusted copy of the tool. It checks the reviewed digest, all six files, both archives against their inventories and the independent launcher digest before opening the key.

```sh
final_digest=$(updatesign seal packages records "$reviewed" "$public" "$seed_file" launcher.exe "$launcher_hash" final)
printf '%s  final/update-v1.json\n' "$final_digest" | shasum -a 256 -c -
```

The new directory contains the unchanged Mac download, the repacked ZIP and tarball, three inventories and the final manifest. The tarball now includes `.bloodscore-install` at its root. Its signature covers a Linux x64 stable release identifier, the version and the original file list. This lets a manual installation verify itself offline, even in a renamed folder. The final inventory covers that file too. The ZIP keeps `register-windows.ps1` and `test-windows.ps1` next to the stable launchers. The two original executables and all resources move into the directory named by the signed application inventory digest. The selector `current` contains that digest, and `.update/<digest>.install` carries the version and signed inventory. The final manifest covers the entire ZIP, including the launchers, selector, scripts and proof.

5. Review `final/update-v1.json` against the original. Only the Windows and Linux package sizes, expanded sizes, checksums and inventory digests should change. Confirm the final digest independently. Sign and verify the exact final files.

```sh
updatesign sign final final "$final_digest" "$public" "$seed_file" "$launcher_hash"
updatesign verify final final "$public"
```

6. Only after both commands succeed, take the eight public files in `final` back to the draft. Replace the draft Windows ZIP and Linux tarball with the certified copies. Leave the Mac package unchanged. Add `update-v1.json`, the raw 64-byte `update-v1.sig` and each package's filename followed by `.inventory`. On each platform download all eight files to a fresh directory and run `updatesign verify downloaded downloaded "$public"`. Check the tag and final manifest digest again. Complete the platform launch and rollback rehearsals before enabling installation.

If a check fails, keep the draft unpublished. Investigate and prepare a fresh set of records. Never reuse a serial for different signed bytes.

## Check the feed without external requests

Run `(cd tools/update/https && blood pkg fetch)` to cache the locked Blood test dependencies. With external networking disabled and loopback available, run `tools/test-update-https.sh`. It runs one local TLS server and maps all requests to its ephemeral port on 127.0.0.1. The server first withholds an asset response until the HTTP client reports cancellation of the request. The next request runs on the same worker. A test-only certificate authority and signing key exercise two independent checks. An untrusted server and a mismatched release key must leave the cache empty. A trusted response must survive an asset redirect and read back with the expected notes. The test also resumes a four-byte archive over HTTPS. Both the original asset request and the redirect must ask for bytes 2 and 3. The final hash covers all four bytes. The last request receives HTTP 429 with a two-minute delay. The transport must return a retry time at least two minutes after the request began.

The production client in `pkg/update/transport.blood` uses the system trust store, public addresses and HTTPS only. Only the loopback test supplies a test CA and permits private addresses. Both paths share the same GET, response limits and header parsing. Blood 0.0.25 labels its HTTP, TLS and cryptography experimental and unaudited and warns against production use. Record that risk in the release decision. The pinned release key authenticates the manifest independently of TLS. Never publish a fixture-signed package.

## Rehearse interrupted transfers

Run `tools/test-update.sh` in a disposable directory. The transfer tests use local fixtures. Each checkpoint belongs to a single installation and signed archive digest and size. No delivery URL is persisted. On a new attempt, the worker starts at the asset ID, requests at most 1 MiB per range and checks the returned start, end, total and body length. A full response replaces the prefix from byte zero. An unusable partial response gets one ordinary request. A lost connection preserves the last completed block.

The Linux x86-64 rehearsal cancels a partial file, resumes a second attempt with twelve bytes missing and pauses before verification. Resuming the accepted offer rechecks the inventory and entire local archive before staging. Check that no transaction folder exists while paused and that the partial disappears after cancellation or successful verification. A changed prefix must fail verification and be discarded. Unexpected files and links must remain untouched.

## Check Studio download controls

Run `blood test --frozen app/studio/updates_tests.blood app/studio/restart_tests.blood`. The headless window uses recorded notices and simulated worker replies. It also runs the download worker with an ineligible destination to check that no request leaves Studio. The installed app still has no live feed.

For a notice alone, expect **View downloads**. For an eligible offer, check the size and select **Install now**. Keep editing and reopen the progress details from Home or the score status bar. Playback pauses the worker at a checkpoint. A lost connection waits for **Resume**. Cancel a paused attempt and confirm that its old replies cannot restart the transfer. A completed download stays ready when the sheet closes. Only **Restart and install** starts the save prompts.

The isolated Linux test in `tools/test-update.sh` exercises the other side of this boundary with signed fixture packages. It checks the accepted release and previous installation in the ready result, then replaces the signed record and verifies that the old offer cannot start another transfer or authorize a switch.

## Rehearse the Windows launchers

Run `tools/test-update.sh` from Git Bash in a Windows developer shell. The test builds the standalone launcher with a disposable public key. It seals two ZIPs with local test programs and extracts the first into a private installation. Both `studio.exe` and `bscore.exe` at the root are copies of the launcher. Staging the second ZIP adds only the new version directory and its signed proof. Both launchers, the scripts and the selector must stay in place. It runs both entry points from another working directory before a trial, after an interrupted switch with a missing selector, and after commit. It checks a relative Unicode score path, spaces, quotes, a trailing backslash, an empty argument, standard output and the child exit code. The old program returns 12 and the new one returns 13. The expected sequence is 12, 12, 13 for each entry point.

Two more processes start through the original launchers before staging. Both stay open throughout the switch. After the last new launch, each old process must respond to a request by reading its own original resource and returning 12. On Windows this exercises both running launchers and both running applications.

The selector contains an inventory digest. Each version has a directory named by that digest and a separate signed inventory in `.update/<digest>.install`. The launcher authenticates the version and compares the files before running a program. Recovery checks the journal, backup selector and both signed installations. A changed resource, missing proof or wrong key stops launch. A changed launcher, a pre-existing proof or an occupied version directory stops staging. The test checks that an unrelated file in each destination survives and that the previous installation still resolves.

The Windows build produces a flat ZIP. The offline signer adds the launchers, version directory, selector and installation proof for publication. In the published 0.1.3 ZIP, check that `current` names a directory containing both applications and that `.update` contains its proof. Keep the entire extracted folder together.

On macOS and Linux this rehearsal uses local executables under the same filenames. Use a native Windows run to check file locks, shell registration, Open With, streams and paths on the release filesystem.

## Rehearse a Windows Studio restart

In a disposable x64 Windows developer shell with Git Bash, the pinned packages and the reference files from the Windows workflow, run `tools/test-update.sh --desktop`. The opt-in `rehearse-upgrade` workflow runs this in addition to the manual upgrade from 0.1.2. Only the disposable hosted runner registers Open With. Keep the desktop available for the five restart runs and the notice check.

The Windows test requests software rendering and starts each run with a fresh profile. It marks the default file association question as answered so an unattended dialog cannot block the window. Studio still asks about daily updates. The log records the window opening, the number of documents loaded and each update action. If a run stops, use the last action to identify which step to repeat.

The process suite tests cancellation after preflight, success, rejection by the candidate and failure of both editors. A helper running from the previous version holds the selector lock, checks both signed installations and probes the candidate programs. It needs the original editor’s explicit shutdown message to proceed. The candidate must verify its own selected version and open the saved session before it can confirm. A failed candidate is reaped before the helper restores the selector and starts the previous editor once. If that fails too, the session record remains.

The desktop test packages 0.1.3 and 0.1.4 in a private workspace with a disposable identity. Only 0.1.3 is installed. Studio checks a local signed release, downloads the ZIP and inventory after Install now, and stages the version behind the original launchers. Windows releases requiring a version above the supported Windows 10 baseline get a browser notice only. The helper checks the release again offline before switching. It can reconstruct the signed ZIP inventory from the new installation proof, both stable launchers and the inventory entries for the two scripts that stay in place.

In two runs Studio opens two projects, appends a measure in the second, cancels the restart, retries and saves. In one run the candidate confirms. In the other it deliberately exits after opening both tabs and before confirmation. The old editor must reopen the same tabs with the edit. A third run chooses Later, quits, removes the local feed and restarts from Help while offline. In the fourth run another writer replaces the contents of the second project during restart. Only the first project may reopen. Choose Later for the changed file. Two ordinary launches must offer it again, even after the first archives the transaction. Compare the archived records with the originals.

The fifth run checks Save As for an edited MusicXML import and an untitled duet. It follows the same steps as the Linux `tabs` run below.

Git Bash and the native launcher can spell the same path differently. The driver uses Studio’s file identity check to verify which documents reopened. The shell then compares the bytes of the original and saved files separately.

All five check the daily preference, journal, selected CLI version, complete version folders, launcher files and saved projects. After both a successful save and a rollback, the driver also runs the Open With command with one filename at a time. For both MSCZ and MSCX the selected Studio must open the named two-measure project and leave its bytes unchanged. The hosted runner checks the registration separately. Never publish these test builds.

### Reopening Windows Studio after an interruption

The stable launcher settles a pending choice before it starts Studio. On ordinary startup Studio verifies that the selector still points to the running version. It checks both signed installations and the settled decision before looking up a session. The session index belongs to the installation path and signing key, so a postponed session remains available through later upgrades.

After the next ordinary window has opened, recorded its outstanding sessions and closed cleanly, Studio takes the selector lock again. It checks the transaction identity, the selected program and the contents of `.update/transaction`. A single rename moves the journal, previous selection and ready record into a fresh archive under `.update`. Both signed versions, their proofs, the launchers and every session stay in place. An unexpected file, missing record or stale window prevents retirement. Keep the retired records and versions for inspection.

## Rehearse Linux eligibility

Run `tools/test-update.sh` as a regular user on Linux x86-64. It builds two tiny local programs and uses an in-memory release source. It records the requests to verify that an extra score, insufficient write access, shared write access or an existing staging directory stops both transfers. A successful trial requests the inventory first, then the archive. The test adds a score again after staging and requires the second check to stop before the journal is written. It then moves that score to safety, switches the test programs and verifies the new installation with its own signed inventory. Other architectures exercise the unsupported-target path.

Before either request, the updater tries to allocate space on the destination volume for the archive, inventory, expanded files and a copy of the current Studio executable. The previous installation already occupies its space and remains available for rollback. The probe releases its allocation before transfer, so later writes can still fail.

For the low-space case, mount an empty 32 MiB tmpfs owned by the test user with mode 0700 inside the disposable Linux x86-64 container. Set `BLOODSCORE_TEST_SMALL_VOLUME` to its absolute path and run the same script. The fixture requests 64 MiB of expanded space. Expect zero requests, no staging directory and the original inventory intact. Discard the volume with the container. Without the variable this case returns early.

The installation can be renamed. Keep the hidden inventory, paths and file modes intact. A restrictive extraction mask can change those modes. For a verified package extracted as a regular user in a new private folder, GNU tar’s `--same-permissions` preserves them. Both the app directory and its parent must be owned and writable by the current user and closed to other writers. A previous trial directory is left alone for recovery. The rehearsal does not enable downloads in Studio.

Staging writes a completion record only after read-back. The rehearsal rebuilds the switch plan from the installed certificate and the cached signed release, with no further requests. A busy cache, a higher release serial even for the same archive, an incomplete record or a changed staged resource must leave the old version launchable. The helper repeats those checks in a separate process before allowing a switch.

## Rehearse startup and recovery

On Linux x86-64, the same script builds two test releases with distinct compiled versions. The old build also runs as a separate helper outside the two installation folders. It holds the discovery and installation locks, launches both staged programs with their matching resource, and checks the files again before writing the journal. After the exchange it starts the candidate in its new location. The helper sends a transaction token through the candidate’s private input pipe. The trial reads the two signed inventories and checks the selected version, pending journal and restart token before replying on its output pipe.

The trial waits for the helper’s answer. A missing or incorrect receipt stops the trial before rollback. On success the helper verifies the selection again and durably commits before sending permission to the trial. The candidate then checks both the exact confirmation and the committed on-disk state. A closed pipe by itself never grants permission. A lost confirmation after commit leaves the new installation selected for recovery.

The script tests a successful trial, a failed startup, a stale reply and an abrupt helper exit immediately after exchange. It removes the discovery cache before starting a fresh recovery process. Recovery checks both signed inventories and reconstructs their order by version. It refuses a changed journal identity or an extra score in the backup. Running recovery twice must keep the same choice. Both desktop and CLI probes must still load their own resource.

The successful probe exits after verifying the helper’s confirmation. The Studio host continues in the same window after confirmation. Run the packaged desktop rehearsal below to check that window and the reopened tabs. The helper runs from a copy of Studio. Only the disposable workspace includes the test entry point, signing fixture and interruption controls.

## Check concurrent launches

For a Linux tarball with an installation certificate, Studio and the CLI take shared locks on the app directory before using its resources. The locks need no new files and follow the directory if the installation is renamed. After locking, each process checks the running executable against its path in that folder. The helper needs exclusive locks on both directories before it can switch or recover. Studio can prepare the handoff while it is running. The helper must wait for Studio to exit before taking over. A second active process defers the switch.

The isolated test keeps a desktop probe and a CLI probe running together before staging. It also checks that a switch cannot proceed with a user of either directory and that neither directory admits an ordinary launch during exchange. After confirmation, the trial takes its own shared lock and checks the durable decision again before continuing.

## Rehearse the recovery copy

At handoff the updater captures the installed Studio executable during a second inventory walk. It can write those bytes only if the complete inventory matches the verified previous installation. It creates a private executable named `recover` in the adjacent update directory, flushes it and checks the file again. A retry can use an identical copy with the expected permissions. A changed file, a link or an incomplete copy stops the handoff and stays in place.

The Linux rehearsal runs that copy for both cutover and offline recovery. On a failed trial it waits for the trial to exit, restores and verifies the previous selection and starts the old program once with the same transaction token. The restored program checks its own resources, the restored journal and the signed installation identities before replying. Both versions must receive explicit permission and obtain a shared lock before continuing. A failed fallback leaves the old selection in place and reports failure. The rehearsal uses test programs and does not open scores.

The isolated programs also rehearse ordinary startup with the fixture public key. After an interrupted exchange the first CLI or Studio launch must restore the previous selection and replace its own process image at the live path before reading resources. The arguments and working directory stay with that launch. Subsequent CLI and desktop launches must keep the same decision. An extra score in the backup blocks that first launch and stays untouched. An unconfigured build takes only the shared lifetime lock. No production key is present.

## Check trial progress

The trial reports installation verification, resource loading, each restored score and the first window in order. Only completion of an expected step renews the 30-second deadline. The helper gets the number of scores without their paths. It rejects skipped steps, repeats beyond that count and incomplete replies. Save prompts belong before handoff and prompts to locate missing files come after confirmation, so this timer only covers unattended startup.

The disposable programs report two project steps. One repeats a step and another stops responding after it loads the resource. The stall test uses a two-second deadline. In both cases the helper must stop the read-only trial and reopen the old version once. Tests with a simulated clock cover multiple scores and fragmented replies.

## Check the initiating editor

In the Linux x86-64 rehearsal the installed desktop probe starts the recovery copy with two private pipes. It sends the transaction token and the number of scores through the pipe. The helper rechecks the release and tries both staged programs while the editor is still running. It then blocks new launches at the installed bin directory and reports both expected application identities. Before shutting down, the editor checks for another user of this installation without releasing its own lock.

A second CLI already running must defer the update. A new CLI must be unable to start while the helper awaits shutdown. Cancelling at that point must leave the journal absent and allow another ordinary launch. Only a complete shutdown message for this transaction followed by EOF allows the helper to take exclusive locks and recheck the trees. Closing the pipe alone leaves the old version selected.

The initiating probe releases its installation lock after simulated shutdown and stays alive to collect the result of the test. An additional pair of runs uses Studio’s private launch arguments. The editor derives its location from the running executable. The helper accepts only the name of its sibling installation. Check both acceptance and a failed candidate followed by a successful fallback. These runs still use the small probe executables.

## Rehearse a Studio session

Run `blood test --frozen app/studio -k "restart"`. The headless tests use temporary projects and a private temporary settings directory. The desktop and the process tests are separate. Neither enables updating an installed application.

Studio checks each clean native project against its saved bytes before recording the file identity, digest, tab order and reading positions. A session contains neither project data nor undo history. A new record cannot overwrite an existing file. A trial checks the session and opens each project from the same bytes it compared. Reading a session leaves the recent files list and the record alone.

If an unchanged project fails to open, the previous version can retry the entire session. A moved or changed file stays pending while the other projects reopen. Even an identical copy at the original path requires a decision if its file identity changed. Acknowledgement retires the exact record used by this trial and keeps only unresolved entries for a later choice. Replacing a record before acknowledgement must leave the replacement untouched.

The Linux process test uses a marker in place of the private session. Both versions derive its identity from the installation location, both signed trees and the private transaction token. The helper gets only the token and project count. Interrupted or unsuccessful restarts leave the marker for recovery. The selected desktop removes it only after it can continue under its own lock.

A Studio build without installation permission ignores the private protocol and rejects its switches as unknown options. Both programs use the same compiled version and public key in `update.distribution`. Disposable rehearsal builds substitute a public test identity. Studio reads the running kernel version for the Linux minimum system check. There is no runtime override. A staged release must match the signed record again after the save prompts. Studio publishes the session after helper preflight and sends shutdown permission only after joining the sound, export and reader workers. During the first window turn only resize events reach the editor. Settings reads, prompts for missing files and parts, and editing wait for confirmation.

The synthetic process tests and the headless score tests do not qualify a platform for release. Rehearse the complete packaged desktop with a disposable home and installation, including the real window, helper exit, changed files and rollback, before enabling installation.

## Retire a completed Linux switch

Ordinary Studio keeps a private list of pending session IDs for this installation and signing key. Each entry comes from a settled journal verified at startup. The list contains no paths and survives later switches. A launch without file arguments offers the newest session first. Choose Later and check that the next session is offered, then reopen the app and check that only acknowledged projects have disappeared. A busy or damaged list must leave the journal available.

The backup stays in place through trial confirmation and the next ordinary Studio launch. After a window has opened and Studio has shut down cleanly, the last editor can retire the transaction. The CLI never retires it. The Linux process rehearsal checks that another running CLI, an extra score or a changed helper prevents cleanup. After either a commit or a rollback, verify that both programs still start and staging is available again.

Retirement moves the entire checked staging directory into a fresh private folder and flushes the move before removing any verified entries. A crash during removal can leave a partial folder named `.retired-…` beside the installation. Startup ignores that folder. No later update sweeps its contents.

## Rehearse two desktop versions on Linux

Run `tools/test-update-desktop.sh` as a regular user in a disposable x86-64 Linux environment with the desktop CI dependencies, the pinned packages and the local reference checkout. Use an offline machine or container. The script makes its own workspace and starts Xvfb. It never uses the running desktop. It needs room for a Blood build store, two installations, two copies of the archive and the restart trials.

The temporary build uses the public test seed and two compiled identities. The test seals both original `tools/app-linux.sh --studio` archives with the same code as the release signer and the manual upgrade test. The test extracts the sealed 0.1.3 tarball to start Studio and serves the sealed 0.1.4 tarball through the local feed. A separate extraction of that download supplies the reference files for comparison after restart.

Studio reads the local listing and signed manifest, then downloads the inventory and archive in ranges. It discovers the installation through its own running executable. The window driver accepts the first-launch choice, opens the offer and asks to install and restart in separate frames. Replies and download progress come through the normal window wake descriptor.

The seven restart and shutdown runs and the notice check each use a fresh home. Check the results in order.

| Result | What the rehearsal checks |
|---|---|
| `tabs 0.1.4` | Open a native score and a MusicXML file. Append a measure to the import, create a flute and cello duet and open both parts. Save the edited import, then cancel the duet’s Save As. Retry and save just the duet. All five tabs must reopen with the flute part in front. |
| `saved 0.1.4` | Append a measure in the second project and cancel at the save question. Both projects stay open and the edit stays unsaved. Restart again and choose Save. The new version reopens the edited project in front with its third measure. |
| `restored 0.1.3` | Repeat the edit, cancellation and save. The candidate reopens the saved edit and exits before confirmation. The previous version restores both projects with the same edit. |
| `quit 0.1.3` | Quit interrupts the listing request while the server is silent. Studio keeps the daily choice and records the attempt. It requests no other release files and records no success. |
| `installed 0.1.4` | Both projects reopen in order, with the second active. |
| `changed 0.1.4` | The active file changes in place between shutdown and restoration. Only the unchanged project opens. Locate appears after confirmation. Choosing Later keeps just the changed file pending through two ordinary launches. |
| `deferred 0.1.4` | After Later and Quit, 0.1.3 is still installed, 0.1.4 is staged and there is no switch journal. With the feed removed and the daily check overdue, Help opens the staged offer without a request. Restart and install reopens both projects in 0.1.4. |

Each run compares the selected installation with its complete reference directory and checks the original files. The driver supplies the Save As picker replies. Studio performs the writes. The test captures the saved bytes before handoff and compares them again after restart, including the import saved before cancellation. The MusicXML source must stay unchanged. These test builds must never be published.

## Check the desktop builds from another platform

With the locked packages available, run `tools/test-update-desktop.sh --check x86_64-pc-windows-msvc` or supply another Blood target such as `x86_64-linux-gnu`. This compiles Studio’s entry point with the release transport, then with the local transport for 0.1.3 and 0.1.4. It checks worker service bindings without linking or opening a window. Run the native rehearsals separately to test the packaged executables.

## Rehearse a notice without installing

All three desktop rehearsals use Studio’s normal update worker. In the temporary checkout the test replaces the transport with `tools/update/desktop/release.blood` and checks that the build uses the public fixture key. A passing rehearsal exercises the local feed only.

On macOS, run `tools/test-update-desktop.sh` with the pinned packages and reference scores. The headless test uses the Mac settings path under a temporary home, opens two projects and checks that the host has no installation destination. It starts no window. On Linux the desktop rehearsal runs the same sequence with the certified installation under a read-only parent. On Windows the last run uses the flat ZIP before the launchers are added.

Expect `notice 0.1.3`. The driver chooses Later on the first signed offer, checks again from Help, skips 0.1.4 and uses Help to view that release anyway. It captures the browser job before the operating system sees it. The test checks the exact GitHub release link, the saved skip choice and three requests each for the listing, manifest and signature. It rejects any package or inventory request, session record or change to the scores or application files.
