// SPDX-License-Identifier: MIT
// Only Blood UI owns the Wayland/X11 connection and its clipboard.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <xcb/xcb.h>
extern uint64_t blood_ui_clipboard_read(uint64_t, uint8_t *, uint64_t);
extern uint64_t blood_ui_clipboard_write(uint64_t, const uint8_t *, uint64_t);
extern uint64_t blood_ui_toggle_fullscreen(uint64_t);
static uint64_t window;

void studio_attach(uint64_t host) { window = host; }

// Blood UI keeps its XID private. Ask X11 which window received the command,
// and leave the parent empty if focus moved away from Studio.
uint64_t studio_portal_parent(uint8_t *out, uint64_t cap) {
    const char *display = getenv("DISPLAY");
    if (!window || !display || !*display) return 0;
    xcb_connection_t *c = xcb_connect(display, NULL);
    xcb_get_input_focus_cookie_t focus = xcb_get_input_focus(c);
    xcb_intern_atom_cookie_t pid = xcb_intern_atom(c, 1, 11, "_NET_WM_PID");
    xcb_get_input_focus_reply_t *win = xcb_get_input_focus_reply(c, focus, NULL);
    xcb_intern_atom_reply_t *atom = xcb_intern_atom_reply(c, pid, NULL);
    int len = 0;
    if (win && win->focus > XCB_INPUT_FOCUS_POINTER_ROOT && atom && atom->atom) {
        xcb_get_property_cookie_t query = xcb_get_property(c, 0, win->focus,
            atom->atom, XCB_ATOM_CARDINAL, 0, 1);
        xcb_get_property_reply_t *owner = xcb_get_property_reply(c, query, NULL);
        if (owner && owner->format == 32 && owner->value_len == 1 &&
            *(uint32_t *)xcb_get_property_value(owner) == (uint32_t)getpid()) {
            len = snprintf((char *)out, cap, "x11:%x", win->focus);
        }
        free(owner);
    }
    free(atom);
    free(win);
    xcb_disconnect(c);
    return len > 0 && (uint64_t)len < cap ? (uint64_t)len : 0;
}
void studio_copy_text(const uint8_t *text, uint64_t n) { blood_ui_clipboard_write(window, text, n); }
uint64_t studio_paste_text(uint8_t *out, uint64_t cap) { return blood_ui_clipboard_read(window, out, cap); }
// Music is only exchanged with MuseScore on the Mac so far.
void studio_copy_music(uint64_t kind, const uint8_t *music, uint64_t len) { (void)kind; (void)music; (void)len; }
uint64_t studio_paste_music(uint8_t *out, uint64_t cap) { (void)out; (void)cap; return 0; }
void studio_full_screen(void) { blood_ui_toggle_fullscreen(window); }

// The shell supplies argv, decorations, title and key bindings. There is
// no global application menu or automatic reassignment of file handlers.
void studio_take_files(void) {}
void studio_take_drops(void) {}
void studio_host_text_focus(uint64_t on) { (void)on; }
void studio_title_bar(void) {}
void studio_title_file(const uint8_t *path, uint64_t n, uint64_t changed) { (void)path; (void)n; (void)changed; }
void studio_menu_build(const uint8_t *rows, uint64_t n) { (void)rows; (void)n; }
void studio_menu_recent(const uint8_t *paths, uint64_t n) { (void)paths; (void)n; }
void studio_menu_state(uint64_t action, uint64_t enabled, uint64_t checked) { (void)action; (void)enabled; (void)checked; }
uint8_t studio_reduce_motion(void) { return 0; }
uint64_t studio_opens_elsewhere(const uint8_t *types, uint64_t n) { (void)types; (void)n; return 0; }
void studio_open_here(const uint8_t *types, uint64_t n) { (void)types; (void)n; }

// No output ports are advertised. Refuse any messages for a previously configured receiver.
void studio_midi_out(const uint8_t *device, uint64_t n) { (void)device; (void)n; }
uint32_t studio_sound_tell(const uint32_t *words, uint64_t n) { (void)words; return n == 0; }
