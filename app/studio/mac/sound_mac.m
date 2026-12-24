// The audio output: a ring of stereo frames that one feeder fills and the device's thread drains.
// Frame counts only grow, so either side can read the other's without a lock.
#import <AudioToolbox/AudioToolbox.h>
#include <stdatomic.h>
#include <unistd.h>

enum { RING = 4096 };
static float g_ring[RING * 2];
static _Atomic uint64_t g_read, g_written, g_cut, g_turn;
static AudioUnit g_unit;

static OSStatus feed(void *ctx, AudioUnitRenderActionFlags *flags, const AudioTimeStamp *when, UInt32 bus, UInt32 n, AudioBufferList *out) {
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
    atomic_store_explicit(&g_read, read + take, memory_order_release);
    return noErr;
}

uint32_t studio_sound_open(void) {
    AudioComponentDescription want = { kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput, kAudioUnitManufacturer_Apple };
    AudioComponent found = AudioComponentFindNext(NULL, &want);
    if (!found || AudioComponentInstanceNew(found, &g_unit)) return 0;
    double rate = 48000;
    AudioStreamBasicDescription format = {
        .mSampleRate = rate, .mFormatID = kAudioFormatLinearPCM, .mFormatFlags = kAudioFormatFlagsNativeFloatPacked,
        .mBytesPerPacket = 8, .mFramesPerPacket = 1, .mBytesPerFrame = 8, .mChannelsPerFrame = 2, .mBitsPerChannel = 32,
    };
    AURenderCallbackStruct callback = { feed, NULL };
    if (AudioUnitSetProperty(g_unit, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &format, sizeof format)
        || AudioUnitSetProperty(g_unit, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &callback, sizeof callback)
        || AudioUnitInitialize(g_unit)) return 0;
    return (uint32_t)rate;
}

void studio_sound_cut(uint64_t turn, uint64_t playing) {
    atomic_store_explicit(&g_cut, atomic_load(&g_written), memory_order_release);
    atomic_store_explicit(&g_turn, turn, memory_order_release);
    if (playing) AudioOutputUnitStart(g_unit); else AudioOutputUnitStop(g_unit);
}

// Queues frames once no more than `most` would wait with them.
uint32_t studio_sound_write(const float *stereo, uint64_t len, uint64_t most) {
    uint64_t n = len / 2, written = atomic_load_explicit(&g_written, memory_order_relaxed);
    for (int tries = 0;; tries++) {
        uint64_t read = atomic_load_explicit(&g_read, memory_order_acquire), cut = atomic_load(&g_cut);
        if (read < cut) read = cut;
        // Just after a cut the device may still be copying dropped frames; writing over them is
        // no worse than the cut itself.
        if (written + n - read <= (most < RING ? most : RING)) break;
        if (tries == 1000) return 0;
        usleep(2000);
    }
    for (uint64_t i = 0; i < n; i++) {
        uint64_t at = (written + i) % RING;
        g_ring[at * 2] = stereo[i * 2];
        g_ring[at * 2 + 1] = stereo[i * 2 + 1];
    }
    atomic_store_explicit(&g_written, written + n, memory_order_release);
    return 1;
}

uint64_t studio_sound_played(uint64_t turn) {
    if (atomic_load_explicit(&g_turn, memory_order_acquire) != turn) return 0;
    uint64_t read = atomic_load(&g_read), cut = atomic_load(&g_cut);
    return read > cut ? read - cut : 0;
}

void studio_sound_close(void) {
    AudioOutputUnitStop(g_unit);
    AudioUnitUninitialize(g_unit);
    AudioComponentInstanceDispose(g_unit);
}
