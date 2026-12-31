// SPDX-License-Identifier: MIT
// The audio output: a ring of stereo frames that one feeder fills and the device's thread drains.
// Frame counts only grow, so either side can read the other's without a lock.
// MIDI messages for a device wait in a second ring, each with the frame it belongs to.
#import <AudioToolbox/AudioToolbox.h>
#import <CoreAudio/HostTime.h>
#include <stdatomic.h>
#include <unistd.h>
#include <mach/mach.h>
#include <mach/semaphore.h>
#include <mach/sync_policy.h>
#include <stdio.h>
#include <stdlib.h>
#include "wire.h"

enum { RING = 4096, NOTES = 4096, BATCH = 64 };
static float g_ring[RING * 2];
static _Atomic uint64_t g_read, g_written, g_cut, g_turn;
static _Atomic bool g_failed;
static AudioUnit g_unit;
static struct { uint64_t frame; uint32_t words[2]; } g_notes[NOTES];
static _Atomic uint64_t g_notes_read, g_notes_written;
static _Atomic uint64_t g_last;  // when the last message was due
static bool g_running;           // the feeder's own
static double g_ticks;           // of the host's clock, in a frame

// In the opt-in sampler, signal the feeder as soon as its one block
// leaves the ring. A timer can otherwise oversleep the entire period.
static semaphore_t available;
static thread_t feeder;
static UInt32 size_before, period;
static uint64_t accepted, submitted;
static bool probe;
enum { HISTORY = 4096 };
static struct {
    uint64_t pulls, dry, missing, jumps, count, time[HISTORY], lead[HISTORY], render[HISTORY];
    double next;
    bool started, clock;
} timing;

static int earlier(const void *a, const void *b) {
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}

static uint64_t percentile(uint64_t *values, uint64_t n) {
    if (n > HISTORY) n = HISTORY;
    qsort(values, n, sizeof *values, earlier);
    return AudioConvertHostTimeToNanos(values[n * 99 / 100]);
}

static void release_feeder(void) {
    if (feeder) {
        thread_standard_policy_data_t normal = {0};
        thread_policy_set(feeder, THREAD_STANDARD_POLICY, (thread_policy_t)&normal, THREAD_STANDARD_POLICY_COUNT);
        mach_port_deallocate(mach_task_self(), feeder);
        feeder = MACH_PORT_NULL;
    }
    if (available) semaphore_destroy(mach_task_self(), available);
    available = MACH_PORT_NULL;
    if (period && probe && timing.pulls)
        fprintf(stderr, "Studio frames=%u pulls=%llu dry=%llu missing=%llu jumps=%llu callback_p99_ns=%llu render_p99_ns=%llu lead_p99_ns=%llu\n",
            period, timing.pulls, timing.dry, timing.missing, timing.jumps,
            percentile(timing.time, timing.pulls), percentile(timing.render, timing.count), percentile(timing.lead, timing.count));
    if (period && !probe && (timing.dry || timing.jumps))
        fprintf(stderr, "Studio audio missed %llu frames in %llu pulls with %llu sample clock jumps.\n",
            timing.missing, timing.dry, timing.jumps);
    if (size_before && size_before != period)
        AudioUnitSetProperty(g_unit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &size_before, sizeof size_before);
    size_before = period = 0;
    probe = false;
}

static bool reserve_feeder(UInt32 frames) {
    UInt32 bytes = sizeof size_before;
    if (AudioUnitGetProperty(g_unit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &size_before, &bytes)
        || AudioUnitSetProperty(g_unit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &frames, sizeof frames)
        || semaphore_create(mach_task_self(), &available, SYNC_POLICY_FIFO, 0)) return false;
    period = frames;
    probe = getenv("BLOODSCORE_SFZ_PROBE") != NULL;
    memset(&timing, 0, sizeof timing);
    uint32_t ms = AudioGetHostClockFrequency() / 1000;
    thread_time_constraint_policy_data_t policy = {
        .period = (uint32_t)(AudioGetHostClockFrequency() * period / 48000),
        .computation = ms, .constraint = 2 * ms, .preemptible = true
    };
    feeder = mach_thread_self();
    accepted = AudioGetCurrentHostTime();
    return thread_policy_set(feeder, THREAD_TIME_CONSTRAINT_POLICY,
        (thread_policy_t)&policy, THREAD_TIME_CONSTRAINT_POLICY_COUNT) == KERN_SUCCESS;
}

// Sends the messages of the frames from `read` to before `end`, the first of which is heard at `start`.
static void tell(uint64_t read, uint64_t end, uint64_t start) {
    struct due all[BATCH];
    size_t n = 0;
    uint64_t at = atomic_load_explicit(&g_notes_read, memory_order_relaxed);
    uint64_t written = atomic_load_explicit(&g_notes_written, memory_order_acquire);
    for (; at < written && g_notes[at % NOTES].frame < end; at++) {
        uint64_t frame = g_notes[at % NOTES].frame;
        uint64_t time = start + (uint64_t)((double)(frame > read ? frame - read : 0) * g_ticks);
        all[n++] = (struct due){ time, { g_notes[at % NOTES].words[0], g_notes[at % NOTES].words[1] } };
        atomic_store_explicit(&g_last, time, memory_order_relaxed);
        if (n == BATCH) { studio_midi_send(all, n); n = 0; }
    }
    if (n) studio_midi_send(all, n);
    atomic_store_explicit(&g_notes_read, at, memory_order_release);
}

static OSStatus feed(void *ctx, AudioUnitRenderActionFlags *flags, const AudioTimeStamp *when, UInt32 bus, UInt32 n, AudioBufferList *out) {
    uint64_t begin = probe ? AudioGetCurrentHostTime() : 0;
    float *to = out->mBuffers[0].mData;
    uint64_t read = atomic_load_explicit(&g_read, memory_order_relaxed);
    uint64_t cut = atomic_load_explicit(&g_cut, memory_order_acquire);
    if (read < cut) read = cut;
    uint64_t have = atomic_load_explicit(&g_written, memory_order_acquire) - read;
    uint32_t take = have < n ? (uint32_t)have : n;
    for (uint32_t i = 0; i < take; i++) {
        uint64_t at = (read + i) % RING;
        to[i * 2] = g_ring[at * 2];
        to[i * 2 + 1] = g_ring[at * 2 + 1];
    }
    memset(to + take * 2, 0, (n - take) * 2 * sizeof(float));
    tell(read, read + take, when->mFlags & kAudioTimeStampHostTimeValid ? when->mHostTime : AudioGetCurrentHostTime());
    if (probe) memset(to, 0, n * 2 * sizeof(float));
    if (period && n != period) atomic_store(&g_failed, true);
    if (period && (take || timing.started)) {
        timing.started = true;
        if (take != n) { timing.dry++; timing.missing += n - take; }
        if (when->mFlags & kAudioTimeStampSampleTimeValid) {
            if (timing.clock && timing.next != when->mSampleTime) timing.jumps++;
            timing.next = when->mSampleTime + n;
            timing.clock = true;
        }
        if (take && probe && (when->mFlags & kAudioTimeStampHostTimeValid) && when->mHostTime >= accepted) {
            uint64_t i = timing.count++ % HISTORY;
            timing.lead[i] = when->mHostTime - accepted;
            timing.render[i] = submitted - accepted;
        }
        atomic_store_explicit(&g_read, read + take, memory_order_release);
        if (take) semaphore_signal(available);
        if (probe) timing.time[timing.pulls++ % HISTORY] = AudioGetCurrentHostTime() - begin;
    } else atomic_store_explicit(&g_read, read + take, memory_order_release);
    return noErr;
}

// Keep the feeder alive even without an output. Retry on the next play.
enum { MIX_RATE = 48000 };
uint32_t studio_sound_open(void) { return MIX_RATE; }

void studio_sound_close(void) {
    if (!g_unit) return;
    AudioOutputUnitStop(g_unit);
    release_feeder();
    AudioUnitUninitialize(g_unit);
    AudioComponentInstanceDispose(g_unit);
    g_unit = NULL;
    g_running = false;
}

static bool open_output(void) {
    AudioComponentDescription want = { kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput, kAudioUnitManufacturer_Apple };
    AudioComponent found = AudioComponentFindNext(NULL, &want);
    if (!found || AudioComponentInstanceNew(found, &g_unit)) return false;
    double rate = MIX_RATE;
    g_ticks = AudioGetHostClockFrequency() / rate;
    AudioStreamBasicDescription format = {
        .mSampleRate = rate, .mFormatID = kAudioFormatLinearPCM, .mFormatFlags = kAudioFormatFlagsNativeFloatPacked,
        .mBytesPerPacket = 8, .mFramesPerPacket = 1, .mBytesPerFrame = 8, .mChannelsPerFrame = 2, .mBitsPerChannel = 32,
    };
    AURenderCallbackStruct callback = { feed, NULL };
    if (AudioUnitSetProperty(g_unit, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &format, sizeof format)
        || AudioUnitSetProperty(g_unit, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &callback, sizeof callback)
        || AudioUnitInitialize(g_unit)) {
        studio_sound_close();
        return false;
    }
    return true;
}

uint32_t studio_sound_cut(uint64_t turn, uint64_t playing) {
    // Stop the callback before taking its cursor, also on a seek. No
    // packet can then both reach the device and count as discarded.
    if (g_running) AudioOutputUnitStop(g_unit);
    if (period) release_feeder();
    g_running = false;
    uint64_t tail = atomic_load(&g_notes_written);
    uint32_t dropped = (uint32_t)(tail - atomic_exchange(&g_notes_read, tail));
    atomic_store_explicit(&g_cut, atomic_load(&g_written), memory_order_release);
    // The feeder stops immediately after a failed write. Preserve that
    // failure for the window until another turn or a retry.
    if (playing || turn != atomic_load(&g_turn)) atomic_store(&g_failed, false);
    atomic_store_explicit(&g_turn, turn, memory_order_release);
    if (!playing) return dropped;
    if ((!g_unit && !open_output())
        || ((playing == 128 || playing == 256) && !reserve_feeder((UInt32)playing))
        || AudioOutputUnitStart(g_unit)) {
        atomic_store(&g_failed, true);
        studio_sound_close();
        return dropped;
    }
    g_running = true;
    return dropped;
}

// Queues messages that go with the frames written next: for each how many frames later it is due, and its two words.
// While the device rests they are sent at once, after what is on its way. Takes all of them or, without room, none: 0.
uint32_t studio_sound_tell(const uint32_t *rows, uint64_t len) {
    uint64_t base = atomic_load_explicit(&g_written, memory_order_relaxed);
    uint64_t at = atomic_load_explicit(&g_notes_written, memory_order_relaxed);
    if (g_running && at - atomic_load_explicit(&g_notes_read, memory_order_acquire) + len / 3 > NOTES) return 0;
    for (uint64_t i = 0; i + 3 <= len; i += 3) {
        if (!g_running) {
            uint64_t now = AudioGetCurrentHostTime(), last = atomic_load(&g_last) + 1;
            struct due one = { now > last ? now : last, { rows[i + 1], rows[i + 2] } };
            atomic_store(&g_last, one.time);
            studio_midi_send(&one, 1);
            continue;
        }
        g_notes[at % NOTES].frame = base + rows[i];
        g_notes[at % NOTES].words[0] = rows[i + 1];
        g_notes[at % NOTES].words[1] = rows[i + 2];
        at++;
    }
    atomic_store_explicit(&g_notes_written, at, memory_order_release);
    return 1 + (uint32_t)(at - atomic_load_explicit(&g_notes_read, memory_order_acquire));
}

// Queues frames once no more than `most` would wait with them.
uint32_t studio_sound_write(const float *stereo, uint64_t len, uint64_t most) {
    if (!g_running) return 0;
    uint64_t n = len / 2, written = atomic_load_explicit(&g_written, memory_order_relaxed);
    for (int tries = 0;; tries++) {
        uint64_t read = atomic_load_explicit(&g_read, memory_order_acquire), cut = atomic_load(&g_cut);
        if (read < cut) read = cut;
        // Just after a cut the device may still be copying dropped frames; writing over them is
        // no worse than the cut itself.
        if (written + n - read <= (most < RING ? most : RING)) break;
        if (tries == 1000) {
            atomic_store(&g_failed, true);
            studio_sound_close();
            return 0;
        }
        usleep(2000);
    }
    for (uint64_t i = 0; i < n; i++) {
        uint64_t at = (written + i) % RING;
        g_ring[at * 2] = stereo[i * 2];
        g_ring[at * 2 + 1] = stereo[i * 2 + 1];
    }
    if (probe) submitted = AudioGetCurrentHostTime();
    atomic_store_explicit(&g_written, written + n, memory_order_release);
    if (period) {
        mach_timespec_t limit = {2, 0};
        if (semaphore_timedwait(available, limit) != KERN_SUCCESS || atomic_load(&g_failed)) {
            atomic_store(&g_failed, true);
            studio_sound_close();
            return 0;
        }
        if (probe) accepted = AudioGetCurrentHostTime();
    }
    return 1;
}

uint64_t studio_sound_played(uint64_t turn) {
    if (atomic_load_explicit(&g_turn, memory_order_acquire) != turn) return 0;
    if (atomic_load(&g_failed)) return UINT64_MAX;
    uint64_t read = atomic_load(&g_read), cut = atomic_load(&g_cut);
    return read > cut ? read - cut : 0;
}
