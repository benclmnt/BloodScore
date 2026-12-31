// SPDX-License-Identifier: MIT
// macOS measurement adapter. A single stereo block passes between the
// producer and the device. Only the producer waits. No Studio state.
#include <AudioToolbox/AudioToolbox.h>
#include <CoreAudio/HostTime.h>
#include <stdatomic.h>
#include <string.h>
#include <mach/mach.h>
#include <mach/semaphore.h>
#include <mach/sync_policy.h>

static semaphore_t available;
static thread_t producer;
static UInt32 frames, previous;

// The producer sleeps between device pulls. Reserve up to 1 ms per
// period for its bounded render loop, then return it to normal priority.
static bool schedule_producer(void) {
    uint32_t ms = AudioGetHostClockFrequency() / 1000;
    thread_time_constraint_policy_data_t timing = {
        .period = (uint32_t)(AudioGetHostClockFrequency() * frames / 48000),
        .computation = ms, .constraint = 2 * ms, .preemptible = true
    };
    producer = mach_thread_self();
    return thread_policy_set(producer, THREAD_TIME_CONSTRAINT_POLICY,
        (thread_policy_t)&timing, THREAD_TIME_CONSTRAINT_POLICY_COUNT) == KERN_SUCCESS;
}

static AudioUnit unit;
static bool muted, running;
static float block[2 * 256];
static uint64_t stamp, target;
static _Atomic bool full, failed;
enum { LIMIT = 4096 };
static struct {
    uint64_t calls, dry, delivered, missing, jumps, timed;
    uint64_t costs[LIMIT], lead[LIMIT];
    double next;
    bool started, clock;
} stats;

static OSStatus pull(void *ctx, AudioUnitRenderActionFlags *flags, const AudioTimeStamp *when,
                     UInt32 bus, UInt32 n, AudioBufferList *out) {
    uint64_t start = AudioGetCurrentHostTime();
    float *to = out->mBuffers[0].mData;
    bool ready = atomic_load_explicit(&full, memory_order_acquire);
    if (n != frames) {
        atomic_store(&failed, true);
        memset(to, 0, n * 8);
        return noErr;
    }
    if (ready && !muted) memcpy(to, block, n * 8);
    else memset(to, 0, n * 8);
    // Ignore silence while opening the device and after the final pull.
    if (stats.delivered == target || (!stats.started && !ready)) return noErr;
    if (stats.calls == LIMIT) { atomic_store(&failed, true); return noErr; }
    stats.started = true;
    if (when->mFlags & kAudioTimeStampSampleTimeValid) {
        if (stats.clock && when->mSampleTime != stats.next) stats.jumps++;
        stats.next = when->mSampleTime + n;
        stats.clock = true;
    }
    if (ready) {
        if ((when->mFlags & kAudioTimeStampHostTimeValid) && when->mHostTime >= stamp)
            stats.lead[stats.timed++] = when->mHostTime - stamp;
        stats.delivered++;
        atomic_store_explicit(&full, false, memory_order_release);
        semaphore_signal(available);
    } else {
        stats.dry++;
        stats.missing += n;
    }
    stats.costs[stats.calls++] = AudioGetCurrentHostTime() - start;
    return noErr;
}

static OSStatus period(UInt32 size) {
    return AudioUnitSetProperty(unit, kAudioDevicePropertyBufferFrameSize,
                                kAudioUnitScope_Global, 0, &size, sizeof size);
}

void probe_close(void) {
    if (!unit) return;
    if (producer) {
        thread_standard_policy_data_t normal = {0};
        thread_policy_set(producer, THREAD_STANDARD_POLICY, (thread_policy_t)&normal, THREAD_STANDARD_POLICY_COUNT);
        mach_port_deallocate(mach_task_self(), producer);
        producer = MACH_PORT_NULL;
    }
    if (running) AudioOutputUnitStop(unit);
    AudioUnitUninitialize(unit);
    if (previous && previous != frames) period(previous);
    AudioComponentInstanceDispose(unit);
    if (available) semaphore_destroy(mach_task_self(), available);
    available = MACH_PORT_NULL;
    unit = NULL;
    running = false;
}

uint32_t probe_open(uint32_t size, uint32_t mute, uint64_t count) {
    if (size != 128 && size != 256) return 0;
    frames = size;
    target = count;
    muted = mute;
    previous = 0;
    memset(&stats, 0, sizeof stats);
    atomic_store(&full, false);
    atomic_store(&failed, false);
    AudioComponentDescription desc = { kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput,
                                      kAudioUnitManufacturer_Apple };
    AudioComponent found = AudioComponentFindNext(NULL, &desc);
    if (!found || AudioComponentInstanceNew(found, &unit)) return 0;
    UInt32 bytes = sizeof previous;
    AudioStreamBasicDescription format = {
        .mSampleRate = 48000, .mFormatID = kAudioFormatLinearPCM,
        .mFormatFlags = kAudioFormatFlagsNativeFloatPacked, .mBytesPerPacket = 8,
        .mFramesPerPacket = 1, .mBytesPerFrame = 8, .mChannelsPerFrame = 2, .mBitsPerChannel = 32
    };
    AURenderCallbackStruct callback = { pull, NULL };
    if (semaphore_create(mach_task_self(), &available, SYNC_POLICY_FIFO, 1)
        || AudioUnitGetProperty(unit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &previous, &bytes)
        || period(size)
        || AudioUnitSetProperty(unit, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &format, sizeof format)
        || AudioUnitSetProperty(unit, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &callback, sizeof callback)
        || AudioUnitInitialize(unit) || AudioOutputUnitStart(unit)) {
        probe_close();
        return 0;
    }
    running = true;
    if (!schedule_producer()) { probe_close(); return 0; }
    return 1;
}

// Return a host timestamp for the instant the producer can accept an event.
uint64_t probe_wait(void) {
    mach_timespec_t limit = { 2, 0 };
    if (semaphore_timedwait(available, limit) != KERN_SUCCESS || atomic_load(&failed)
        || atomic_load_explicit(&full, memory_order_acquire)) return 0;
    return AudioGetCurrentHostTime();
}

void probe_submit(uint64_t start, const float *data, uint64_t n) {
    if (n != 2 * frames) { atomic_store(&failed, true); return; }
    stamp = start;
    memcpy(block, data, n * sizeof(float));
    atomic_store_explicit(&full, true, memory_order_release);
}

// Read statistics only after stopping the callback.
uint64_t probe_result(uint64_t *values, uint64_t n, uint64_t *cost, uint64_t m, uint64_t *lead, uint64_t l) {
    if (running || atomic_load(&failed) || n != 4 || stats.calls > m || stats.timed > l) return 0;
    values[0] = stats.dry;
    values[1] = stats.missing;
    values[2] = stats.jumps;
    values[3] = stats.timed;
    for (size_t i = 0; i < stats.calls; i++) cost[i] = AudioConvertHostTimeToNanos(stats.costs[i]);
    for (size_t i = 0; i < stats.timed; i++) lead[i] = AudioConvertHostTimeToNanos(stats.lead[i]);
    return stats.calls;
}

// Keep cache policy local to this measurement descriptor.
#include <fcntl.h>
#include <unistd.h>
uint32_t probe_cold(const char *path, uint64_t length, uint64_t at, void *buffer, uint64_t count) {
    if (!length || path[length-1]) return 0;
    int fd = open(path, O_RDONLY);
    if (fd < 0) return 0;
    bool ok = fcntl(fd, F_NOCACHE, 1) == 0 && pread(fd, buffer, count, at) == (ssize_t)count;
    close(fd);
    return ok;
}
