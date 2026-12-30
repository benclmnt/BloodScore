#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Drive the Linux feeder with a PCM that stops draining after a partial write.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/test.c" <<'C'
#define _GNU_SOURCE
#include <assert.h>
#include <stdarg.h>
#include <sys/ioctl.h>
#include <unistd.h>
#define ioctl device_ioctl
#define write device_write
#define usleep skip_sleep
#define close device_close
static int device_ioctl(int fd, unsigned long request, ...);
static ssize_t device_write(int fd, const void *data, size_t len);
static int skip_sleep(useconds_t us) { assert(us == 2000); return 0; }
static int device_close(int fd) { assert(fd == 42); return 0; }
#include "sound.c"

static int drops, prepares, attempts, stalled, partial;
static int device_ioctl(int fd, unsigned long request, ...) {
    assert(fd == 42);
    if (request == SNDRV_PCM_IOCTL_DELAY) {
        va_list args;
        va_start(args, request);
        *va_arg(args, snd_pcm_sframes_t *) = stalled ? 2048 : 0;
        va_end(args);
    } else if (request == SNDRV_PCM_IOCTL_DROP) {
        drops++;
    } else {
        assert(request == SNDRV_PCM_IOCTL_PREPARE);
        prepares++;
        stalled = 0;
    }
    return 0;
}
static ssize_t device_write(int fd, const void *data, size_t len) {
    assert(fd == 42);
    attempts++;
    if (attempts == 1) {
        stalled = 1;
        partial = 1;
        return 4;
    }
    if (stalled) {
        errno = EAGAIN;
        return -1;
    }
    if (partial) {
        assert(len == 1020 && *(const int16_t *)data == 32767);
        partial = 0;
    }
    return len;
}
int main(void) {
    float samples[512] = {0, 0, 1};
    pcm = 42;
    turn = 1;
    assert(studio_sound_write(samples, 512, 4096));
    assert(drops == 1 && prepares == 1 && studio_sound_played(1) == 256);
    // Once more than a hardware buffer has been accepted, the PCM
    // must have drained. A second independent stall can recover too.
    for (int i = 0; i < 8; i++) assert(studio_sound_write(samples, 512, 4096));
    stalled = 1;
    assert(studio_sound_write(samples, 512, 4096));
    assert(drops == 2 && prepares == 2 && studio_sound_played(1) == 2560);
    // A device that immediately fills again must still signal failure.
    stalled = 1;
    assert(!studio_sound_write(samples, 512, 4096));
    assert(drops == 2 && pcm == -1 && studio_sound_played(1) == UINT64_MAX);
    assert(studio_sound_played(2) == 0);
}
C
cc -Wall -Wextra -Werror -pthread -I"$ROOT/app/studio/linux" "$tmp/test.c" -o "$tmp/test"
"$tmp/test"
