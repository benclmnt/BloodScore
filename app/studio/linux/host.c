// SPDX-License-Identifier: MIT
// The descriptor passed to ui watches the ALSA sequencer and cross-thread wakes.
// All state except the wake descriptor belongs to the window thread.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sound/asequencer.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include "../mac/post.h"

static _Atomic int wake = -1;
static int events = -1, seq = -1;
static struct snd_seq_port_subscribe input;
static char wanted[16];
static bool enabled;
static uint8_t devices[65536];
static size_t pending;

uint64_t studio_resources(uint8_t *out, uint64_t cap) {
    char path[4096];
    ssize_t n = readlink("/proc/self/exe", path, sizeof path);
    if (n <= 0 || n == sizeof path) return 0;
    char *end = memrchr(path, '/', n);
    if (!end) return 0;
    size_t dir = end - path;
    const char suffix[] = "/../Resources";
    if (dir + sizeof suffix - 1 > cap) return 0;
    memcpy(out, path, dir);
    memcpy(out + dir, suffix, sizeof suffix - 1);
    return dir + sizeof suffix - 1;
}

void studio_host_wake(void) {
    int fd = atomic_load(&wake);
    if (fd >= 0) while (eventfd_write(fd, 1) < 0 && errno == EINTR) {}
}

static bool watch(int fd) {
    struct epoll_event event = {.events = EPOLLIN, .data.fd = fd};
    return epoll_ctl(events, EPOLL_CTL_ADD, fd, &event) == 0;
}

static bool same(struct snd_seq_addr a, struct snd_seq_addr b) {
    return a.client == b.client && a.port == b.port;
}

// The saved port wins, then the current keyboard, then the first one.
// ALSA can reuse an address before we read PORT_EXIT. Honor that removal
// even if the replacement is already visible. This releases held keys and
// lets PORT_START create a new subscription at the same address.
static void keyboards(const struct snd_seq_addr *removed) {
    devices[0] = MSG_DEVICES;
    pending = 1;
    if (seq < 0) return;
    struct snd_seq_client_info client = {.client = 0};
    struct snd_seq_addr next = {0};
    int best = 0;
    while (ioctl(seq, SNDRV_SEQ_IOCTL_QUERY_NEXT_CLIENT, &client) == 0) {
        if (client.client == input.dest.client) continue;
        struct snd_seq_port_info port = {.addr = {client.client, 255}};
        while (ioctl(seq, SNDRV_SEQ_IOCTL_QUERY_NEXT_PORT, &port) == 0) {
            if (removed && same(port.addr, *removed)) continue;
            unsigned need = SNDRV_SEQ_PORT_CAP_READ | SNDRV_SEQ_PORT_CAP_SUBS_READ;
            if ((port.capability & need) != need || (port.capability & SNDRV_SEQ_PORT_CAP_NO_EXPORT)) continue;
            char id[16], row[96];
            snprintf(id, sizeof id, "%u:%u", port.addr.client, port.addr.port);
            int n = snprintf(row, sizeof row, "%s%s\t%.64s", pending > 1 ? "\n" : "", id, port.name);
            if (n <= 0 || (size_t)n > sizeof devices - pending) continue;
            for (char *s = strchr(row, '\t') + 1; *s; s++) if (*s == '\n' || *s == '\t' || *s == '\r') *s = ' ';
            memcpy(devices + pending, row, n);
            pending += n;
            int rank = !strcmp(id, wanted) ? 3 : same(input.sender, port.addr) ? 2 : 1;
            if (enabled && rank > best) {
                best = rank;
                next = port.addr;
            }
        }
    }
    if (same(next, input.sender)) return;
    if (input.sender.client) ioctl(seq, SNDRV_SEQ_IOCTL_UNSUBSCRIBE_PORT, &input);
    input.sender = next;
    if (next.client && ioctl(seq, SNDRV_SEQ_IOCTL_SUBSCRIBE_PORT, &input) < 0)
        input.sender = (struct snd_seq_addr){0};
}

void studio_midi(uint64_t on, const uint8_t *device, uint64_t len) {
    if (len >= sizeof wanted) len = 0;
    if (len) memcpy(wanted, device, len);
    wanted[len] = 0;
    enabled = on && strcmp(wanted, "none");
    keyboards(NULL);
    studio_host_wake();
}

int32_t studio_host_start(void) {
    if (events >= 0) return events;
    events = epoll_create1(EPOLL_CLOEXEC);
    if (events < 0) return -1;
    int fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);
    if (fd < 0 || !watch(fd)) {
        if (fd >= 0) close(fd);
        close(events);
        return events = -1;
    }
    atomic_store(&wake, fd);
    seq = open("/dev/snd/seq", O_RDWR | O_NONBLOCK | O_CLOEXEC);
    if (seq >= 0) {
        struct snd_seq_port_info port = {
            .name = "BloodScore", .capability = SNDRV_SEQ_PORT_CAP_WRITE | SNDRV_SEQ_PORT_CAP_SUBS_WRITE,
            .type = SNDRV_SEQ_PORT_TYPE_MIDI_GENERIC | SNDRV_SEQ_PORT_TYPE_APPLICATION
        };
        int client = -1;
        if (ioctl(seq, SNDRV_SEQ_IOCTL_CLIENT_ID, &client) == 0) port.addr.client = client;
        if (client < 0 || ioctl(seq, SNDRV_SEQ_IOCTL_CREATE_PORT, &port) < 0 || !watch(seq)) {
            close(seq);
            seq = -1;
        } else {
            input.dest = port.addr;
            struct snd_seq_port_subscribe changes = {
                .sender = {SNDRV_SEQ_CLIENT_SYSTEM, SNDRV_SEQ_PORT_SYSTEM_ANNOUNCE}, .dest = port.addr
            };
            ioctl(seq, SNDRV_SEQ_IOCTL_SUBSCRIBE_PORT, &changes);
        }
    }
    keyboards(NULL);
    studio_host_wake();
    return events;
}

uint64_t studio_host_waiting(void) { return pending != 0; }

// HostMsg.decode expects a key and velocity (zero means release), or a controller and value.
static size_t midi_message(const struct snd_seq_event *e, const uint8_t *bytes, size_t len, uint8_t *out, size_t cap) {
    if (!input.sender.client || !same(input.sender, e->source) || cap < 3) return 0;
    switch (e->type) {
    case SNDRV_SEQ_EVENT_NOTEON:
    case SNDRV_SEQ_EVENT_NOTEOFF:
        out[0] = MSG_KEY;
        out[1] = e->data.note.note & 127;
        out[2] = e->type == SNDRV_SEQ_EVENT_NOTEON ? e->data.note.velocity & 127 : 0;
        return 3;
    case SNDRV_SEQ_EVENT_CONTROLLER:
        out[0] = MSG_CONTROL;
        out[1] = e->data.control.param & 127;
        out[2] = e->data.control.value & 127;
        return 3;
    case SNDRV_SEQ_EVENT_SYSEX:
        if (len < 6 || len - 1 > cap || bytes[0] != 0xf0 || bytes[1] != 0x7f ||
            bytes[3] != 6 || bytes[len - 1] != 0xf7) return 0;
        out[0] = MSG_MACHINE;
        memcpy(out + 1, bytes + 1, len - 2);
        return len - 1;
    default:
        return 0;
    }
}

uint64_t studio_host_next(uint8_t *out, uint64_t cap) {
    static uint8_t batch[65536];
    static size_t pos, end;
    eventfd_t count;
    if (wake >= 0) while (eventfd_read(wake, &count) < 0 && errno == EINTR) {}
    for (;;) {
        if (pending) {
            size_t n = pending;
            pending = 0;
            if (n > cap) return 0;
            memcpy(out, devices, n);
            return n;
        }
        if (seq < 0) return 0;
        struct snd_seq_event e;
        if (end - pos < sizeof e) {
            ssize_t n = read(seq, batch, sizeof batch);
            if (n < 0 && errno == EINTR) continue;
            if (n < (ssize_t)sizeof e) return 0;
            pos = 0;
            end = n;
        }
        memcpy(&e, batch + pos, sizeof e);
        pos += sizeof e;
        size_t len = e.flags & SNDRV_SEQ_EVENT_LENGTH_MASK ? e.data.ext.len : 0;
        if (len > end - pos) { pos = end; continue; }
        pos += len;
        if (e.source.client == SNDRV_SEQ_CLIENT_SYSTEM) {
            if (e.type == SNDRV_SEQ_EVENT_PORT_EXIT) keyboards(&e.data.addr);
            else if (e.type == SNDRV_SEQ_EVENT_PORT_START || e.type == SNDRV_SEQ_EVENT_PORT_CHANGE) keyboards(NULL);
            continue;
        }
        size_t n = midi_message(&e, batch + pos - len, len, out, cap);
        if (n) return n;
    }
}
