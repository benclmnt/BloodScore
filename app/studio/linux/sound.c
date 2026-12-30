// SPDX-License-Identifier: MIT
// SoundHost over the Linux PCM device ABI. Only the feeder opens, writes, cuts and
// closes the device. The window can ask for the playback position at any time.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <sound/asound.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <unistd.h>

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static int pcm = -1;
static int failed;
static uint64_t retry_after;
static uint64_t turn, written;
enum { MIX_RATE = 48000, PERIOD = 256, PERIODS = 8, BUFFER_FRAMES = PERIOD * PERIODS };

static void exact(struct snd_pcm_hw_params *hw, int field, unsigned value) {
    hw->intervals[field - SNDRV_PCM_HW_PARAM_FIRST_INTERVAL] =
        (struct snd_interval){.min = value, .max = value, .integer = 1};
}

static int configure(int fd) {
    struct snd_pcm_hw_params hw = {.rmask = UINT_MAX};
    hw.masks[SNDRV_PCM_HW_PARAM_ACCESS].bits[0] = 1u << SNDRV_PCM_ACCESS_RW_INTERLEAVED;
    hw.masks[SNDRV_PCM_HW_PARAM_FORMAT].bits[0] = 1u << SNDRV_PCM_FORMAT_S16_LE;
    hw.masks[SNDRV_PCM_HW_PARAM_SUBFORMAT].bits[0] = 1u << SNDRV_PCM_SUBFORMAT_STD;
    for (int i = 0; i <= SNDRV_PCM_HW_PARAM_LAST_INTERVAL - SNDRV_PCM_HW_PARAM_FIRST_INTERVAL; i++)
        hw.intervals[i].max = UINT_MAX;
    exact(&hw, SNDRV_PCM_HW_PARAM_CHANNELS, 2);
    exact(&hw, SNDRV_PCM_HW_PARAM_RATE, MIX_RATE);
    exact(&hw, SNDRV_PCM_HW_PARAM_PERIOD_SIZE, PERIOD);
    exact(&hw, SNDRV_PCM_HW_PARAM_PERIODS, PERIODS);
    if (ioctl(fd, SNDRV_PCM_IOCTL_HW_PARAMS, &hw) < 0) return -1;
    struct snd_pcm_sw_params sw = {
        .period_step = 1, .avail_min = PERIOD, .xfer_align = 1,
        .start_threshold = 1, .stop_threshold = BUFFER_FRAMES, .boundary = BUFFER_FRAMES
    };
    while (sw.boundary <= (LONG_MAX - BUFFER_FRAMES) / 2) sw.boundary *= 2;
    return ioctl(fd, SNDRV_PCM_IOCTL_SW_PARAMS, &sw);
}

// Keep the feeder alive when the device is busy or absent. Each play can retry.
uint32_t studio_sound_open(void) { return MIX_RATE; }

static int open_pcm(void) {
    for (int card = 0; card < 32; card++) {
        for (int device = 0; device < 32; device++) {
            char path[64];
            snprintf(path, sizeof path, "/dev/snd/pcmC%dD%dp", card, device);
            int fd = open(path, O_WRONLY | O_CLOEXEC | O_NONBLOCK);
            if (fd < 0) continue;
            if (configure(fd) == 0 && ioctl(fd, SNDRV_PCM_IOCTL_PREPARE) == 0) return fd;
            close(fd);
        }
    }
    return -1;
}

uint32_t studio_sound_cut(uint64_t next, uint64_t playing) {
    pthread_mutex_lock(&lock);
    if (pcm >= 0 && (ioctl(pcm, SNDRV_PCM_IOCTL_DROP) < 0 ||
                     (playing && ioctl(pcm, SNDRV_PCM_IOCTL_PREPARE) < 0))) {
        close(pcm);
        pcm = -1;
    }
    if (playing && pcm < 0) {
        pthread_mutex_unlock(&lock);
        int fd = open_pcm();
        pthread_mutex_lock(&lock);
        pcm = fd;
    }
    // The feeder stops immediately after a failed write. Preserve that
    // turn's error until the window observes it or starts a new turn.
    if (playing || next != turn) failed = playing && pcm < 0;
    turn = next;
    retry_after = 0;
    written = 0;
    pthread_mutex_unlock(&lock);
    return 0;
}

static uint64_t queued(void) {
    snd_pcm_sframes_t frames = 0;
    return ioctl(pcm, SNDRV_PCM_IOCTL_DELAY, &frames) == 0 && frames > 0 ? (uint64_t)frames : 0;
}

uint64_t studio_sound_played(uint64_t which) {
    pthread_mutex_lock(&lock);
    uint64_t result = 0;
    if (which == turn && failed) result = UINT64_MAX;
    else if (which == turn && written) {
        uint64_t delay = queued();
        if (written > delay) result = written - delay;
    }
    pthread_mutex_unlock(&lock);
    return result;
}

// A nonblocking write can accept a prefix. Never replay it, even after an underrun.
static int write_frames(const float *samples, uint64_t len, uint64_t most) {
    int16_t data[512];
    if (len > 512 || len % 2 || len / 2 > most) return 0;
    for (uint64_t i = 0; i < len; i++) {
        float x = samples[i];
        data[i] = x >= 1 ? 32767 : x <= -1 ? -32768 : x == x ? (int16_t)(x * 32767) : 0;
    }
    uint64_t at = 0;
    int blocked = 0;
    for (int tries = 0; at < len && tries < 1000; tries++) {
        pthread_mutex_lock(&lock);
        ssize_t n = 0;
        if (queued() <= most - (len - at) / 2) {
            n = write(pcm, data + at, (len - at) * sizeof *data);
            if (n > 0) {
                written += n / 4;
                at += n / 2;
            } else if (n < 0) {
                int err = errno;
                if (err == EAGAIN || err == EINTR || (err == EPIPE && ioctl(pcm, SNDRV_PCM_IOCTL_PREPARE) == 0)) n = 0;
            }
        }
        // The buffer normally drains in 43 ms. After half a second without
        // progress, reset the PCM. Accepting more than a full buffer after
        // the reset shows it drained again, so a later stall can retry.
        if (n > 0) blocked = 0;
        if (!n && ++blocked == 250 && written >= retry_after) {
            retry_after = written + BUFFER_FRAMES + 1;
            if (ioctl(pcm, SNDRV_PCM_IOCTL_DROP) < 0 ||
                ioctl(pcm, SNDRV_PCM_IOCTL_PREPARE) < 0) n = -1;
        }
        pthread_mutex_unlock(&lock);
        if (n < 0) return 0;
        if (!n) usleep(2000);
    }
    return at == len;
}

uint32_t studio_sound_write(const float *samples, uint64_t len, uint64_t most) {
    if (pcm < 0) return 0;
    if (write_frames(samples, len, most)) return 1;
    pthread_mutex_lock(&lock);
    failed = 1;
    close(pcm);
    pcm = -1;
    pthread_mutex_unlock(&lock);
    return 0;
}

void studio_sound_close(void) {
    pthread_mutex_lock(&lock);
    if (pcm >= 0) close(pcm);
    pcm = -1;
    failed = 0;
    written = 0;
    pthread_mutex_unlock(&lock);
}
