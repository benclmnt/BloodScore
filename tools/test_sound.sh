#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The queue of MIDI messages in app/studio/mac/sound_mac.m, with this in the place of the device: it asks for frames.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/test.m" <<'C'
#include "sound_mac.m"
#include <assert.h>
#include <stdio.h>
static uint32_t got[2 * NOTES];
static size_t count;
void studio_midi_send(const struct due *all, size_t n) { for (size_t i = 0; i < n; i++) got[count++] = all[i].words[0]; }
static void ask(uint32_t frames) {
    static float out[2 * 1024];
    AudioBufferList to = { 1, { { 2, sizeof out, out } } };
    AudioUnitRenderActionFlags flags = 0;
    AudioTimeStamp when = { 0 };
    feed(NULL, &flags, &when, 0, frames, &to);
}
int main(void) {
    static float quiet[2 * 256];
    static uint32_t many[3 * (NOTES + 1)];
    uint32_t attack[3] = { 0, 0x20903c50, 0 }, end[3] = { 0, 0x20803c00, 0 };
    g_ticks = 1;
    // Held and stopped before any frame is written: the end goes out at once, and the attack no more after the next start.
    studio_sound_cut(1, 1);
    assert(studio_sound_tell(attack, 3));
    studio_sound_cut(2, 0);
    assert(studio_sound_tell(end, 3) && count == 1 && got[0] == end[1]);
    studio_sound_cut(3, 1);
    assert(studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 1);
    // What is told after a cut with the first frame does.
    studio_sound_cut(4, 1);
    assert(studio_sound_tell(attack, 3) && studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 2 && got[1] == attack[1]);
    // All messages or none; there is room again once the device has asked for the frames.
    count = 0;
    for (int i = 0; i <= NOTES; i++) many[i * 3 + 1] = i;
    assert(!studio_sound_tell(many, 3 * (NOTES + 1)));
    assert(studio_sound_tell(many, 3 * NOTES) && !studio_sound_tell(end, 3));
    assert(studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == NOTES && got[NOTES - 1] == NOTES - 1);
    assert(studio_sound_tell(end, 3) && studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == NOTES + 1 && got[NOTES] == end[1]);
    puts("ok: the queue of MIDI messages");
}
C
clang -fobjc-arc -Wall -I "$ROOT/app/studio/mac" "$tmp/test.m" -o "$tmp/test" -framework AudioToolbox -framework CoreAudio -framework Foundation
"$tmp/test"
