// SPDX-License-Identifier: MIT
// Messages to the UI loop. Kinds are mirrored by `HostMsg.decode` in host.blood.
#include <stddef.h>
#include <stdint.h>

enum {
    MSG_ACTION = 1, MSG_OPEN = 2, MSG_SAVE = 3, MSG_ALERT = 4, MSG_ZOOM = 5, MSG_RECENT = 6, MSG_PICK = 7, MSG_KEY = 8, MSG_DEVICES = 9, MSG_MODS = 10, MSG_FOLDER = 11, MSG_CHOSEN = 12, MSG_DROP = 13, MSG_NIGHT = 14, MSG_CONTROL = 15, MSG_MACHINE = 16, MSG_RECEIVERS = 17,
    MSG_NOTHING = 0   // only wakes the loop
};

// Queues a message and wakes the loop; from any thread, once `studio_host_start` has run.
void studio_post(uint8_t kind, const void *bytes, size_t len);
