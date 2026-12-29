// SPDX-License-Identifier: MIT
// Session bus transport. The portal messages and responses are encoded in Blood.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/time.h>
#include <unistd.h>

static int send_all(int fd, const void *data, size_t n) {
    const uint8_t *p = data;
    while (n) {
        ssize_t sent = send(fd, p, n, MSG_NOSIGNAL);
        if (sent < 0 && errno == EINTR) continue;
        if (sent <= 0) return 0;
        p += sent;
        n -= sent;
    }
    return 1;
}

static int auth(int fd, const char *line, const char *expected) {
    if (!send_all(fd, line, strlen(line))) return 0;
    char reply[512];
    for (size_t i = 0; i < sizeof reply; i++) {
        if (recv(fd, &reply[i], 1, 0) != 1) return 0;
        if (reply[i] == '\n') return i >= strlen(expected) && !memcmp(reply, expected, strlen(expected));
    }
    return 0;
}

static int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

uint32_t studio_process_id(void) { return (uint32_t)getpid(); }

// Optional Sway IPC transport. A stale compositor socket must not block a dialog.
int32_t studio_sway_open(void) {
    const char *path = getenv("SWAYSOCK");
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    if (!path || *path != '/' || strlen(path) >= sizeof addr.sun_path) return -1;
    strcpy(addr.sun_path, path);
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return -1;
    struct timeval limit = {.tv_usec = 500000};
    if (!setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &limit, sizeof limit) &&
        !setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof limit) &&
        !connect(fd, (struct sockaddr *)&addr, sizeof addr)) return fd;
    close(fd);
    return -1;
}

int32_t studio_bus_open(uint64_t print) {
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    socklen_t length = sizeof addr;
    const char *path = getenv("DBUS_SESSION_BUS_ADDRESS");
    int abstract = path && !strncmp(path, "unix:abstract=", 14);
    if (abstract || (path && !strncmp(path, "unix:path=", 10))) {
        path += abstract ? 14 : 10;
        size_t n = 0;
        char *name = addr.sun_path + (abstract ? 1 : 0);
        while (*path && *path != ',' && *path != ';') {
            if (n >= sizeof addr.sun_path - 1) return -1;
            char c = *path++;
            if (c == '%') {
                int hi = hex_digit(*path++);
                if (hi < 0) return -1;
                int lo = hex_digit(*path++);
                if (lo < 0) return -1;
                c = (char)(hi * 16 + lo);
                if (!c) return -1;
            }
            name[n++] = c;
        }
        if (!n) return -1;
        // The leading NUL selects the abstract namespace. Trailing padding
        // would become part of the socket name, unlike a filesystem path.
        if (abstract) length = offsetof(struct sockaddr_un, sun_path) + 1 + n;
    } else {
        const char *dir = getenv("XDG_RUNTIME_DIR");
        if (!dir || dir[0] != '/' || snprintf(addr.sun_path, sizeof addr.sun_path, "%s/bus", dir) >= (int)sizeof addr.sun_path) return -1;
    }
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return -1;
    char uid[24], line[96] = "AUTH EXTERNAL ";
    snprintf(uid, sizeof uid, "%u", getuid());
    for (size_t i = 0; uid[i]; i++) snprintf(line + strlen(line), 3, "%02x", (unsigned char)uid[i]);
    strcat(line, "\r\n");
    if (connect(fd, (struct sockaddr *)&addr, length) == 0 &&
        send_all(fd, "", 1) && auth(fd, line, "OK ") &&
        (!print || auth(fd, "NEGOTIATE_UNIX_FD\r\n", "AGREE_UNIX_FD")) &&
        send_all(fd, "BEGIN\r\n", 7)) return fd;
    close(fd);
    return -1;
}

void studio_bus_close(int32_t fd) { close(fd); }

uint32_t studio_bus_send(int32_t fd, const uint8_t *p, uint64_t n, const uint8_t *pdf, uint64_t bytes) {
    if (!bytes) return send_all(fd, p, n);
    int file = memfd_create("BloodScore.pdf", MFD_CLOEXEC);
    if (file < 0) return 0;
    size_t pos = 0;
    while (pos < bytes) {
        ssize_t done = write(file, pdf + pos, bytes - pos);
        if (done < 0 && errno == EINTR) continue;
        if (done <= 0) { close(file); return 0; }
        pos += done;
    }
    if (lseek(file, 0, SEEK_SET) != 0) { close(file); return 0; }
    struct iovec io = {.iov_base = (void *)p, .iov_len = n};
    union { struct cmsghdr header; char buf[CMSG_SPACE(sizeof(int))]; } control = {0};
    struct msghdr msg = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = control.buf, .msg_controllen = sizeof control.buf};
    struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
    c->cmsg_level = SOL_SOCKET;
    c->cmsg_type = SCM_RIGHTS;
    c->cmsg_len = CMSG_LEN(sizeof file);
    memcpy(CMSG_DATA(c), &file, sizeof file);
    ssize_t sent = sendmsg(fd, &msg, MSG_NOSIGNAL);
    close(file);
    return sent > 0 && send_all(fd, p + sent, n - sent);
}

uint64_t studio_bus_read(int32_t fd, uint8_t *out, uint64_t len) {
    while (len) {
        ssize_t n = recv(fd, out, len, 0);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return 0;
        out += n;
        len -= n;
    }
    return 1;
}
