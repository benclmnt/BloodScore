// SPDX-License-Identifier: MIT
// MIDI output: what the sound device's thread hands to the MIDI side.
#include <stddef.h>
#include <stdint.h>

// A message as one or two words of a universal MIDI packet, and the host time it is due at.
struct due { uint64_t time; uint32_t words[2]; };

// Sends messages to the chosen device, if there is one; from any thread, without waiting.
void studio_midi_send(const struct due *all, size_t n);
