#!/bin/bash
# SPDX-License-Identifier: MIT
# PRIVATE, disposable timing proof. Reference material never enters a build.
set -eu
cd "$(dirname "$0")/../.."
ref=${DROP_REFERENCE:-../design-ref/splash/drop.webm}
mkdir -p design/review/compare
ffmpeg -v error -y -i "$ref" -i out/drop/downbeat-wide.mp4 -an -filter_complex "
  [0:v]select='eq(n,80)+eq(n,88)+eq(n,96)+eq(n,116)+eq(n,132)+eq(n,156)+eq(n,172)',crop=720:516:280:204,scale=360:258,setsar=1,tile=1x7[left];
  [1:v]select='eq(n,42)+eq(n,49)+eq(n,55)+eq(n,64)+eq(n,71)+eq(n,83)+eq(n,92)',crop=1080:774:420:120,scale=360:258,setsar=1,tile=1x7[right];
  [left][right]hstack" -frames:v 1 design/review/compare/drop.png
