#!/bin/bash
# SPDX-License-Identifier: MIT
# No Bloodshot store, FFI or media in the product. Build a private standalone
# film in the SDK workspace layout required by 0.1.1 (docs/setup.md).
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD
sdk=${BLOODSHOT_SRC:-$root/../design-ref/bloodshot}
engine=$root/out/drop-engine
out=$root/out/drop
mkdir -p "$out" "$engine"
case "${1:-render}" in
  proof|render|rig) ;;
  print) exec node design/drop/print.mjs ;;
  *) echo 'build.sh [proof|render|print|rig]' >&2; exit 2;;
esac
[[ $(git -C "$sdk" rev-parse HEAD) == 1ca33aca9fbf14abd09101b44e9251150b5f2fd5 ]]
[[ $(bloodshot --version) == 'bloodshot 0.1.1' ]]
if [[ ! -d $engine/.toolchain ]]; then
  rsync -a --exclude .git --exclude .blood --exclude target "$sdk/" "$engine/"
  (cd "$engine" && ./scripts/bloodshot setup)
fi
cp design/drop/downbeat.blood "$engine/src/examples/flagship/"
(cd "$engine" && ./scripts/bloodshot build downbeat)
if [[ ${1:-render} == rig ]]; then
  node design/intro/plates.mjs
  exec node design/intro/build.mjs
fi
cd "$out"
film=("$engine/target/downbeat" --scale 1 --shutter-samples 1 --shutter-deg 144 --no-audio)
"${film[@]}" --size 1920x1080 --lint --json > lint.json
# Check every exposure in order, not just a montage of beats. Names written
# by --stills have no padding; QA sorts lexically, so rename at ingestion.
expose() {
  local size=$1 destination=$2 tmp at n
  tmp=$(mktemp -d work.XXXXXXXX)
  at=$(printf 'f%d,' {0..149})
  "${film[@]}" --size "$size" --stills "$tmp" --at "${at%,}" > "$destination.log" 2>&1 || { tail -20 "$destination.log"; return 1; }
  mkdir -p "$destination"
  for n in {0..149}; do mv "$tmp/f$n.png" "$destination/$(printf '%03d' "$n").png"; done
  rmdir "$tmp"
}
expose 480x270 proof
bloodshot measure contour proof/021.png --json > fall.json
bloodshot measure probe proof/064.png --at '0.5,0.71;0.5,0.5;0.1,0.1' --json > ink.json
bloodshot qa --frames proof --fps 60 --flicker --json > proof.json
[[ ${1:-render} != proof ]] || exit 0
expose 1920x1080 full
cd "$root"
node design/drop/print.mjs
