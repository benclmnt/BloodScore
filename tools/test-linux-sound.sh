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

static int drops, prepares, attempts, stalled;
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
        return 4;
    }
    if (stalled) {
        errno = EAGAIN;
        return -1;
    }
    assert(len == 1020 && *(const int16_t *)data == 32767);
    return len;
}
int main(void) {
    float samples[512] = {0, 0, 1};
    pcm = 42;
    turn = 1;
    assert(studio_sound_write(samples, 512, 4096));
    assert(drops == 1 && prepares == 1 && studio_sound_played(1) == 256);
    // A device that immediately fills again must still signal failure.
    stalled = 1;
    assert(!studio_sound_write(samples, 512, 4096));
    assert(drops == 1 && pcm == -1 && studio_sound_played(1) == UINT64_MAX);
    assert(studio_sound_played(2) == 0);
}
C
cc -Wall -Wextra -Werror -pthread -I"$ROOT/app/studio/linux" "$tmp/test.c" -o "$tmp/test"
"$tmp/test"
