#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The queue of MIDI messages in app/studio/mac/sound_mac.m, with this in the place of the device: it asks for frames.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/test.m" <<'C'
#import <AudioToolbox/AudioToolbox.h>
// Only ask() advances the callback. No live audio unit or MIDI device.
#define AudioOutputUnitStart(unit) noErr
#define AudioOutputUnitStop(unit) ((void)0)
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
    g_unit = (AudioUnit)1;
    // A queued attack cut before its first frame needs no release.
    studio_sound_cut(1, 1);
    assert(studio_sound_tell(attack, 3) == 2);
    assert(studio_sound_cut(2, 0) == 1 && count == 0);
    studio_sound_cut(3, 1);
    assert(studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 0);
    // What is told after a cut with the first frame does.
    studio_sound_cut(4, 1);
    assert(studio_sound_tell(attack, 3) && studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 1 && got[0] == attack[1]);
    // The attack was delivered, the release is still waiting. A pause
    // reports exactly one discarded packet. The feeder ends that key.
    end[0] = 100;
    assert(studio_sound_tell(end, 3) == 2 && studio_sound_write(quiet, 512, RING));
    assert(studio_sound_cut(5, 0) == 1);
    end[0] = 0;
    assert(studio_sound_tell(end, 3) == 1 && count == 2 && got[1] == end[1]);
    assert(studio_sound_cut(6, 1) == 0);
    assert(studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 2);
    // Seek while playing, with a pair that straddles the callback.
    end[0] = 128;
    assert(studio_sound_tell(attack, 3) == 2 && studio_sound_tell(end, 3) == 3);
    assert(studio_sound_write(quiet, 512, RING));
    ask(128);
    assert(count == 3 && got[2] == attack[1]);
    assert(studio_sound_cut(7, 1) == 1);
    end[0] = 0;
    assert(studio_sound_tell(end, 3) == 2 && studio_sound_write(quiet, 512, RING));
    ask(256);
    assert(count == 4 && got[3] == end[1]);
    assert(studio_sound_cut(8, 1) == 0);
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
