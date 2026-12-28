// SPDX-License-Identifier: MIT
// Only Blood UI owns the Wayland/X11 connection and its clipboard.
#include <stdint.h>
extern uint64_t blood_ui_clipboard_read(uint64_t, uint8_t *, uint64_t);
extern uint64_t blood_ui_clipboard_write(uint64_t, const uint8_t *, uint64_t);
extern uint64_t blood_ui_toggle_fullscreen(uint64_t);
static uint64_t window;

void studio_attach(uint64_t host) { window = host; }
void studio_copy_text(const uint8_t *text, uint64_t n) { blood_ui_clipboard_write(window, text, n); }
uint64_t studio_paste_text(uint8_t *out, uint64_t cap) { return blood_ui_clipboard_read(window, out, cap); }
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
