// SPDX-License-Identifier: MIT
#include "native.h"
#include <mmsystem.h>
#include <stdio.h>

static HMIDIIN input;
static HMIDIOUT output;
static SRWLOCK lock = SRWLOCK_INIT;
static int listen;
static char source[256], receiver[256];

// WinMM returns long messages through the window. Static buffers stay valid
// even when a queued completion arrives after a device change.
static MIDIHDR headers[2];
static char packets[2][1024];

static void close_input(void) {
    if (input) {
        midiInStop(input);
        midiInReset(input);
        for (unsigned i = 0; i < ARRAYSIZE(headers); ++i)
            midiInUnprepareHeader(input, &headers[i], sizeof(MIDIHDR));
        midiInClose(input);
        input = NULL;
    }
}

static void close_output(void) {
    AcquireSRWLockExclusive(&lock);
    if (output) {
        midiOutReset(output);
        midiOutClose(output);
        output = NULL;
    }
    ReleaseSRWLockExclusive(&lock);
}

void midi_close(void) { close_input(); close_output(); }

// WinMM enumeration indices can change after a hotplug. Include device identity
// and number only the duplicates of a particular model.
static void enumerate(int out) {
    UINT n = out ? midiOutGetNumDevs() : midiInGetNumDevs();
    char *rows = calloc(n + 1, 512);
    if (!rows) return;
    size_t at = 0;
    for (UINT i = 0; i < n; i++) {
        MIDIINCAPSW in;
        MIDIOUTCAPSW dest;
        if (out ? midiOutGetDevCapsW(i, &dest, sizeof dest) : midiInGetDevCapsW(i, &in, sizeof in)) continue;
        WCHAR *name = out ? dest.szPname : in.szPname;
        char id[256], label[160] = {0};
        utf8(name, (uint8_t *)label, sizeof(label) - 1);
        for (char *c = label; *c; c++) if (*c == '\t' || *c == '\n' || *c == '\r') *c = ' ';
        unsigned copy = 0;
        do {
            snprintf(id, sizeof id, "%u-%u-%s-%u\t", out ? dest.wMid : in.wMid,
                     out ? dest.wPid : in.wPid, label, copy++);
        } while (strstr(rows, id));
        at += snprintf(rows + at, 512, "%s%s\n", id, label);
        id[strlen(id) - 1] = 0;
        if (out && !strcmp(id, receiver)) {
            AcquireSRWLockExclusive(&lock);
            midiOutOpen(&output, i, 0, 0, CALLBACK_NULL);
            ReleaseSRWLockExclusive(&lock);
        } else if (!out && listen && !input && (!*source || !strcmp(id, source))) {
            if (!midiInOpen(&input, i, (DWORD_PTR)studio_window, 0, CALLBACK_WINDOW)) {
                for (unsigned j = 0; j < ARRAYSIZE(headers); ++j) {
                    headers[j] = (MIDIHDR){ .lpData = packets[j], .dwBufferLength = sizeof packets[j] };
                    if (!midiInPrepareHeader(input, &headers[j], sizeof(MIDIHDR)))
                        midiInAddBuffer(input, &headers[j], sizeof(MIDIHDR));
                }
                midiInStart(input);
            }
        }
    }
    studio_post(out ? MSG_RECEIVERS : MSG_DEVICES, rows, at);
    free(rows);
}

void midi_changed(void) {
    midi_close();
    enumerate(0);
    enumerate(1);
}

void studio_midi(uint64_t on, const uint8_t *device, uint64_t len) {
    listen = on && len < sizeof source;
    if (listen && len) memcpy(source, device, len);
    source[listen ? len : 0] = 0;
    close_input();
    enumerate(0);
}

void studio_midi_out(const uint8_t *device, uint64_t len) {
    if (len >= sizeof receiver) len = 0;
    if (len) memcpy(receiver, device, len);
    receiver[len] = 0;
    close_output();
    enumerate(1);
}

void midi_received(UINT msg, WPARAM from, LPARAM value) {
    if (!input || from != (WPARAM)input) return;
    if (msg != MM_MIM_DATA) {
        MIDIHDR *h = (MIDIHDR *)value;
        if ((h != &headers[0] && h != &headers[1]) || !(h->dwFlags & MHDR_DONE)) return;
        const uint8_t *p = (const uint8_t *)h->lpData;
        DWORD n = h->dwBytesRecorded;
        if (msg == MM_MIM_LONGDATA && n >= 6 && n <= h->dwBufferLength && p[0] == 0xf0
                && p[1] == 0x7f && p[3] == 6 && p[n-1] == 0xf7)
            studio_post(MSG_MACHINE, p+1, n-2);
        h->dwBytesRecorded = 0;
        midiInAddBuffer(input, h, sizeof *h);
        return;
    }
    DWORD data = (DWORD)value;
    unsigned op = (data >> 4) & 15;
    uint8_t pair[] = { (data >> 8) & 127, op == 8 ? 0 : (data >> 16) & 127 };
    if (op == 8 || op == 9) studio_post(MSG_KEY, pair, 2);
    if (op == 11) studio_post(MSG_CONTROL, pair, 2);
}

// WinMM carries MIDI 1.0. Preserve the note velocity when Wire uses MIDI 2.0.
void studio_midi_send(const struct due *all, size_t n) {
    AcquireSRWLockShared(&lock);
    if (output) for (size_t i = 0; i < n; i++) {
        uint32_t word = all[i].words[0];
        uint32_t value = word >> 28 == 4 ? all[i].words[1] >> 25 : word & 127;
        midiOutShortMsg(output, ((word >> 16) & 255) | (word & 0x7f00) | (value << 16));
    }
    ReleaseSRWLockShared(&lock);
}
