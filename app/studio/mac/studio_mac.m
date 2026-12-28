// SPDX-License-Identifier: MIT
// macOS services `pkg/ui` has no portable API for: the app menu, open/save panels, alerts, files opened
// from Finder, and pinch zoom. Results come back as messages: a queue plus a pipe that wakes the UI loop.
#import <AppKit/AppKit.h>
#import <PDFKit/PDFKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <objc/runtime.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <unistd.h>
#include "post.h"

static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static NSMutableArray<NSData *> *g_queue;
static int g_pipe[2] = { -1, -1 };
static bool g_text_focus = false;
static id g_magnify_monitor, g_mods_monitor;

void studio_post(uint8_t kind, const void *bytes, size_t len) {
    NSMutableData *d = [NSMutableData dataWithBytes:&kind length:1];
    [d appendBytes:bytes length:len];
    pthread_mutex_lock(&g_mu);
    [g_queue addObject:d];
    pthread_mutex_unlock(&g_mu);
    (void)write(g_pipe[1], "!", 1);
}

void studio_host_wake(void) { studio_post(MSG_NOTHING, NULL, 0); }

static void post_str(uint8_t kind, NSString *s) {
    NSData *d = [s dataUsingEncoding:NSUTF8StringEncoding];
    studio_post(kind, d.bytes, d.length);
}

static NSString *str(const uint8_t *p, uint64_t n) {
    return [[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding] ?: @"";
}

@interface StudioTarget : NSObject <NSMenuItemValidation>
@end

@implementation StudioTarget
- (void)pick:(NSMenuItem *)item {
    uint16_t action = (uint16_t)item.tag;
    studio_post(MSG_ACTION, &action, 2);
}
// Items of menus that pop up are numbered in 32 bits, little-endian: a menu of sounds holds more than 16 would number.
- (void)popped:(NSMenuItem *)item {
    uint32_t n = (uint32_t)item.tag;
    uint8_t m[4] = { (uint8_t)n, (uint8_t)(n >> 8), (uint8_t)(n >> 16), (uint8_t)(n >> 24) };
    studio_post(MSG_PICK, m, 4);
}
// Whether the system is dark. The appearance of a window is the app's own, and that of `NSApp` would follow it.
- (void)night:(NSNotification *)n {
    (void)n;
    uint8_t on = [[NSUserDefaults.standardUserDefaults stringForKey:@"AppleInterfaceStyle"] isEqual:@"Dark"];
    studio_post(MSG_NIGHT, &on, 1);
}
- (void)recent:(NSMenuItem *)item { post_str(MSG_RECENT, item.representedObject); }
- (BOOL)validateMenuItem:(NSMenuItem *)item {
    // While a text field has focus, Cmd+Z/X/C/V/A belong to it, but not what is picked from a menu of its own.
    if (g_text_focus && item.action != @selector(popped:) && item.keyEquivalentModifierMask == NSEventModifierFlagCommand && item.keyEquivalent.length == 1 &&
        [@"zxcva" containsString:item.keyEquivalent]) return NO;
    return ![item.representedObject isEqual:@NO];
}
- (void)openDocuments:(NSAppleEventDescriptor *)event reply:(NSAppleEventDescriptor *)reply {
    (void)reply;
    NSAppleEventDescriptor *list = [event paramDescriptorForKeyword:keyDirectObject];
    for (NSInteger i = 1; i <= list.numberOfItems; i++) {
        NSString *path = [list descriptorAtIndex:i].fileURLValue.path;
        if (path) post_str(MSG_OPEN, path);
    }
}
@end

static StudioTarget *g_target;
static NSMutableDictionary<NSNumber *, NSMutableArray<NSMenuItem *> *> *g_items;
static NSMenu *g_recent;

// Takes files from the Finder, those the app is started with too: AppKit hands them out while it launches, before
// there is a window, so this comes first. They wait in the queue.
void studio_take_files(void) {
    g_queue = [NSMutableArray array];
    g_target = [StudioTarget new];
    [NSNotificationCenter.defaultCenter addObserverForName:NSApplicationWillFinishLaunchingNotification object:nil queue:nil usingBlock:^(NSNotification *n) {
        (void)n;
        [NSAppleEventManager.sharedAppleEventManager setEventHandler:g_target andSelector:@selector(openDocuments:reply:)
                                                       forEventClass:kCoreEventClass andEventID:kAEOpenDocuments];
    }];
}

uint64_t studio_host_waiting(void) { return g_queue.count; }

// Starts passing on messages; returns the descriptor to watch, or -1.
int32_t studio_host_start(void) {
    if (g_pipe[0] >= 0) return g_pipe[0];
    if (pipe(g_pipe) != 0) return -1;
    for (int i = 0; i < 2; i++) {
        fcntl(g_pipe[i], F_SETFL, O_NONBLOCK);
        fcntl(g_pipe[i], F_SETFD, FD_CLOEXEC);
    }
    if (g_queue.count) (void)write(g_pipe[1], "!", 1);
    [NSDistributedNotificationCenter.defaultCenter addObserver:g_target selector:@selector(night:)
                                                          name:@"AppleInterfaceThemeChangedNotification" object:nil];
    [g_target night:nil];
    g_magnify_monitor = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskMagnify handler:^NSEvent *(NSEvent *e) {
        NSView *v = e.window.contentView;
        NSPoint p = [v convertPoint:e.locationInWindow fromView:nil];
        float m[3] = { (float)e.magnification, (float)p.x, (float)(v.isFlipped ? p.y : v.bounds.size.height - p.y) };
        studio_post(MSG_ZOOM, m, sizeof m);
        return nil;
    }];
    // `pkg/ui` tells only the view with the keyboard; the bits are those of `ui.engine.mac_mods`.
    g_mods_monitor = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskFlagsChanged handler:^NSEvent *(NSEvent *e) {
        NSEventModifierFlags f = e.modifierFlags;
        uint8_t bits = (f & NSEventModifierFlagCommand ? 1 : 0) | (f & NSEventModifierFlagShift ? 2 : 0) |
                       (f & NSEventModifierFlagOption ? 4 : 0) | (f & NSEventModifierFlagControl ? 8 : 0);
        studio_post(MSG_MODS, &bits, 1);
        return e;
    }];
    return g_pipe[0];
}

// Copies the next message into `out`; returns its length, 0 when none is waiting.
uint64_t studio_host_next(uint8_t *out, uint64_t cap) {
    @autoreleasepool {
        char drain[64];
        while (read(g_pipe[0], drain, sizeof drain) > 0) {}
        pthread_mutex_lock(&g_mu);
        NSData *d = g_queue.firstObject;
        uint64_t n = 0;
        if (d) {
            [g_queue removeObjectAtIndex:0];
            n = d.length <= cap ? d.length : 0;
            memcpy(out, d.bytes, n);
        }
        pthread_mutex_unlock(&g_mu);
        return n;
    }
}

void studio_host_text_focus(uint64_t on) { g_text_focus = on != 0; }

// Puts the entries of tab-separated rows into `root`: depth, kind (menu, item, grayed or ticked item, separator,
// recent files), action, key, modifier bits, title. Those of the menu bar go before its last one.
static void fill_menu(NSMenu *root, NSString *rows, BOOL bar) {
    NSMutableArray<NSMenu *> *stack = [NSMutableArray arrayWithObject:root];
    for (NSString *line in [rows componentsSeparatedByString:@"\n"]) {
        NSArray<NSString *> *f = [line componentsSeparatedByString:@"\t"];
        if (f.count != 6) continue;
        NSUInteger depth = (NSUInteger)f[0].integerValue;
        [stack removeObjectsInRange:NSMakeRange(depth + 1, stack.count - depth - 1)];
        NSMenu *menu = stack.lastObject;
        unichar kind = [f[1] characterAtIndex:0];
        if (kind == 's') { [menu addItem:NSMenuItem.separatorItem]; continue; }
        if (kind == 'r') { g_recent = menu; continue; }
        NSMenuItem *it = [[NSMenuItem alloc] initWithTitle:f[5] action:nil keyEquivalent:f[3]];
        if (kind == 'm') {
            it.submenu = [[NSMenu alloc] initWithTitle:f[5]];
            [stack addObject:it.submenu];
        } else {
            NSInteger mods = f[4].integerValue;
            it.keyEquivalentModifierMask = (mods & 1 ? NSEventModifierFlagCommand : 0) | (mods & 2 ? NSEventModifierFlagShift : 0) |
                                           (mods & 4 ? NSEventModifierFlagOption : 0) | (mods & 8 ? NSEventModifierFlagControl : 0);
            it.tag = f[2].integerValue;
            it.target = g_target;
            it.action = bar ? @selector(pick:) : @selector(popped:);
            if (kind == 'g') it.representedObject = @NO;
            if (kind == 't') it.state = NSControlStateValueOn;
            if (bar) {
                NSNumber *key = @(it.tag);
                if (!g_items[key]) g_items[key] = [NSMutableArray array];
                [g_items[key] addObject:it];
            }
        }
        if (bar && depth == 0) [root insertItem:it atIndex:root.numberOfItems - 1];
        else [menu addItem:it];
    }
}

// Builds the app menu.
// The system App and Window menus installed by `pkg/ui` stay; everything between them is replaced.
void studio_menu_build(const uint8_t *p, uint64_t len) {
    @autoreleasepool {
        NSMenu *bar = NSApp.mainMenu;
        if (!bar || !g_target) return;
        while (bar.numberOfItems > 2) [bar removeItemAtIndex:1];
        g_items = [NSMutableDictionary dictionary];
        fill_menu(bar, str(p, len), YES);
    }
}

// Shows a menu at a point of the window's contents, from the top left. It has the mouse until it closes, so it
// opens once the event that asked for it is dealt with.
void studio_menu_pop(const uint8_t *p, uint64_t len, double x, double y) {
    @autoreleasepool {
        NSString *rows = str(p, len);
        dispatch_async(dispatch_get_main_queue(), ^{
            NSView *v = (NSApp.keyWindow ?: NSApp.mainWindow).contentView;
            if (!v) return;
            NSMenu *menu = [[NSMenu alloc] initWithTitle:@""];
            fill_menu(menu, rows, NO);
            [menu popUpMenuPositioningItem:nil atLocation:NSMakePoint(x, v.isFlipped ? y : v.bounds.size.height - y) inView:v];
        });
    }
}

void studio_menu_state(uint64_t action, uint64_t enabled, uint64_t checked) {
    @autoreleasepool {
        for (NSMenuItem *it in g_items[@((NSInteger)action)]) {
            it.representedObject = enabled ? nil : @NO;
            it.state = checked ? NSControlStateValueOn : NSControlStateValueOff;
        }
    }
}

// Replaces the "Open recent" entries with newline-separated paths, keeping the rows below them.
void studio_menu_recent(const uint8_t *p, uint64_t len) {
    @autoreleasepool {
        while (g_recent.numberOfItems && [g_recent itemAtIndex:0].action == @selector(recent:)) [g_recent removeItemAtIndex:0];
        NSInteger at = 0;
        for (NSString *path in [str(p, len) componentsSeparatedByString:@"\n"]) {
            if (!path.length) continue;
            NSMenuItem *it = [[NSMenuItem alloc] initWithTitle:path.lastPathComponent action:@selector(recent:) keyEquivalent:@""];
            it.representedObject = path;
            it.target = g_target;
            [g_recent insertItem:it atIndex:at++];
        }
    }
}

static NSArray<UTType *> *types(NSString *exts) {
    NSMutableArray *out = [NSMutableArray array];
    for (NSString *x in [exts componentsSeparatedByString:@" "]) {
        UTType *t = [UTType typeWithFilenameExtension:x];
        if (t) [out addObject:t];
    }
    return out;
}

static void present_panel(NSSavePanel *panel, void (^done)(NSModalResponse)) {
    if (NSApp.keyWindow) [panel beginSheetModalForWindow:NSApp.keyWindow completionHandler:done];
    else [panel beginWithCompletionHandler:done];
}

// Asks for scores to open (space-separated extensions); every pick posts MSG_CHOSEN.
void studio_open_panel(const uint8_t *exts, uint64_t exts_len, const uint8_t *dir, uint64_t dir_len) {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.allowsMultipleSelection = YES;
    panel.allowedContentTypes = types(str(exts, exts_len));
    if (dir_len) panel.directoryURL = [NSURL fileURLWithPath:str(dir, dir_len)];
    present_panel(panel, ^(NSModalResponse r) {
        if (r != NSModalResponseOK) return;
        for (NSURL *u in panel.URLs) post_str(MSG_CHOSEN, u.path);
    });
}

// Asks for a folder, which can be made there and then; posts MSG_FOLDER.
void studio_folder_panel(const uint8_t *dir, uint64_t dir_len) {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.canChooseFiles = NO;
    panel.canChooseDirectories = YES;
    panel.canCreateDirectories = YES;
    if (dir_len) panel.directoryURL = [NSURL fileURLWithPath:str(dir, dir_len)];
    present_panel(panel, ^(NSModalResponse r) {
        if (r == NSModalResponseOK) post_str(MSG_FOLDER, panel.URL.path);
    });
}

// Asks where to save; posts MSG_SAVE with `tag` (one byte) and the path, empty when cancelled.
void studio_save_panel(const uint8_t *path, uint64_t path_len, const uint8_t *exts, uint64_t exts_len, uint64_t tag) {
    NSString *initial = str(path, path_len);
    NSSavePanel *panel = [NSSavePanel savePanel];
    panel.allowedContentTypes = types(str(exts, exts_len));
    panel.nameFieldStringValue = initial.lastPathComponent;
    if (initial.isAbsolutePath) panel.directoryURL = [NSURL fileURLWithPath:initial.stringByDeletingLastPathComponent];
    present_panel(panel, ^(NSModalResponse r) {
        NSMutableData *d = [NSMutableData dataWithBytes:&(uint8_t){ (uint8_t)tag } length:1];
        if (r == NSModalResponseOK) [d appendData:[panel.URL.path dataUsingEncoding:NSUTF8StringEncoding]];
        studio_post(MSG_SAVE, d.bytes, d.length);
    });
}

// The job that prints a PDF on paper of its pages' size, without margins, or nil if it can't be read.
static NSPrintOperation *print_job(NSData *pdf, NSString *title) {
    PDFDocument *doc = [[PDFDocument alloc] initWithData:pdf];
    if (!doc.pageCount) return nil;
    NSSize size = [[doc pageAtIndex:0] boundsForBox:kPDFDisplayBoxMediaBox].size;
    NSPrintInfo *info = [NSPrintInfo.sharedPrintInfo copy];
    info.orientation = size.width > size.height ? NSPaperOrientationLandscape : NSPaperOrientationPortrait;
    info.paperSize = size;
    info.leftMargin = info.rightMargin = info.topMargin = info.bottomMargin = 0;
    NSPrintOperation *op = [doc printOperationForPrintInfo:info scalingMode:kPDFPrintPageScaleNone autoRotate:NO];
    op.jobTitle = title;
    op.printPanel.options |= NSPrintPanelShowsPaperSize | NSPrintPanelShowsOrientation;
    return op;
}

// Shows the print panel for a PDF; returns 0 if it can't be read.
uint64_t studio_print(const uint8_t *pdf, uint64_t pdf_len, const uint8_t *title, uint64_t title_len) {
    NSPrintOperation *op = print_job([NSData dataWithBytes:pdf length:pdf_len], str(title, title_len));
    if (!op) return 0;
    if (NSApp.keyWindow) [op runOperationModalForWindow:NSApp.keyWindow delegate:nil didRunSelector:NULL contextInfo:NULL];
    else [op runOperation];
    return 1;
}

// Shows a sheet with newline-separated buttons; posts MSG_ALERT with `tag` and the button index.
void studio_alert(const uint8_t *title, uint64_t title_len, const uint8_t *text, uint64_t text_len,
                  const uint8_t *buttons, uint64_t buttons_len, uint64_t tag) {
    NSAlert *a = [NSAlert new];
    a.messageText = str(title, title_len);
    a.informativeText = str(text, text_len);
    for (NSString *b in [str(buttons, buttons_len) componentsSeparatedByString:@"\n"]) [a addButtonWithTitle:b];
    void (^done)(NSModalResponse) = ^(NSModalResponse r) {
        uint8_t m[2] = { (uint8_t)tag, (uint8_t)(r - NSAlertFirstButtonReturn) };
        studio_post(MSG_ALERT, m, 2);
    };
    // On its own it would hold up the loop, and with that the files that came with the launch.
    NSWindow *on = NSApp.keyWindow ?: NSApp.mainWindow;
    for (NSWindow *w in NSApp.windows) if (!on && w.visible && w.canBecomeMainWindow) on = w;
    if (on) [a beginSheetModalForWindow:on completionHandler:done];
    else done([a runModal]);
}

void studio_open_url(const uint8_t *url, uint64_t len) { [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:str(url, len)]]; }

static UTType *type_of(NSString *ext) { return [UTType typeWithFilenameExtension:ext]; }

// Whether files with the first of these space-separated extensions could open in this app but do so in another; 2 as long as
// nobody works with the app, to ask again later. Not for a program without a bundle, which none can open in.
uint64_t studio_opens_elsewhere(const uint8_t *exts, uint64_t len) {
    @autoreleasepool {
        if (!NSApp.keyWindow) return 2;
        NSURL *me = NSBundle.mainBundle.bundleURL;
        if (![me.pathExtension isEqualToString:@"app"]) return 0;
        UTType *type = type_of([str(exts, len) componentsSeparatedByString:@" "].firstObject);
        NSURL *now = type ? [NSWorkspace.sharedWorkspace URLForApplicationToOpenContentType:type] : nil;
        NSString *its = now ? [NSBundle bundleWithURL:now].bundleIdentifier : nil;
        return type && ![its isEqualToString:NSBundle.mainBundle.bundleIdentifier];
    }
}

// Has files with these extensions open in this app from now on.
void studio_open_here(const uint8_t *exts, uint64_t len) {
    @autoreleasepool {
        for (NSString *ext in [str(exts, len) componentsSeparatedByString:@" "]) {
            UTType *type = type_of(ext);
            if (type) [NSWorkspace.sharedWorkspace setDefaultApplicationAtURL:NSBundle.mainBundle.bundleURL toOpenContentType:type completionHandler:nil];
        }
    }
}

uint8_t studio_reduce_motion(void) { @autoreleasepool { return NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion; } }

void studio_reveal(const uint8_t *path, uint64_t len) {
    NSURL *file = [NSURL fileURLWithPath:str(path, len)];
    if ([file checkResourceIsReachableAndReturnError:nil]) [NSWorkspace.sharedWorkspace activateFileViewerSelectingURLs:@[file]];
    else [NSWorkspace.sharedWorkspace openURL:file.URLByDeletingLastPathComponent];
}

void studio_copy_text(const uint8_t *text, uint64_t len) {
    @autoreleasepool {
        [NSPasteboard.generalPasteboard clearContents];
        [NSPasteboard.generalPasteboard setString:str(text, len) forType:NSPasteboardTypeString];
    }
}

// The names Qt gives MuseScore's application/musescore/stafflist, symbollist and symbol on the pasteboard (QMacMimeAny), in the
// order of ms_mscx.CopyKind.
static NSPasteboardType const music_types[] = {
    @"com.trolltech.anymime.application--musescore--stafflist",
    @"com.trolltech.anymime.application--musescore--symbollist",
    @"com.trolltech.anymime.application--musescore--symbol",
};
enum { MUSIC_TYPES = sizeof music_types / sizeof *music_types };
static NSInteger own_music = -1;

void studio_copy_music(uint64_t kind, const uint8_t *music, uint64_t len) {
    @autoreleasepool {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        [board clearContents];
        if (len && kind < MUSIC_TYPES) [board setData:[NSData dataWithBytes:music length:len] forType:music_types[kind]];
        own_music = board.changeCount;
    }
}

uint64_t studio_paste_music(uint8_t *out, uint64_t cap) {
    @autoreleasepool {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        if (board.changeCount == own_music) return 0;
        NSData *d = nil;
        for (int i = 0; !d && i < MUSIC_TYPES; i++) d = [board dataForType:music_types[i]];
        if (d.length <= cap) memcpy(out, d.bytes, d.length);
        return d.length;
    }
}

uint64_t studio_paste_text(uint8_t *out, uint64_t cap) {
    @autoreleasepool {
        NSData *d = [[NSPasteboard.generalPasteboard stringForType:NSPasteboardTypeString] dataUsingEncoding:NSUTF8StringEncoding];
        if (d.length <= cap) memcpy(out, d.bytes, d.length);
        return d.length;
    }
}

static NSArray<NSURL *> *files_of(id<NSDraggingInfo> drag) {
    return [drag.draggingPasteboard readObjectsForClasses:@[ NSURL.class ] options:@{ NSPasteboardURLReadingFileURLsOnlyKey: @YES }];
}

static NSDragOperation drag_over(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)self, (void)op;
    return files_of(drag).count ? NSDragOperationCopy : NSDragOperationNone;
}

static BOOL drag_drop(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)op;
    NSView *v = self;
    NSPoint p = [v convertPoint:drag.draggingLocation fromView:nil];
    float at[2] = { (float)p.x, (float)(v.isFlipped ? p.y : v.bounds.size.height - p.y) };
    NSArray<NSURL *> *files = files_of(drag);
    for (NSURL *file in files) {
        NSMutableData *d = [NSMutableData dataWithBytes:at length:sizeof at];
        [d appendData:[file.path dataUsingEncoding:NSUTF8StringEncoding]];
        studio_post(MSG_DROP, d.bytes, d.length);
    }
    return files.count > 0;
}

// The view of the window is of a class of `pkg/ui`, which leaves files that are dragged alone.
void studio_take_drops(void) {
    NSView *v = (NSApp.mainWindow ?: NSApp.windows.firstObject).contentView;
    if (!v) return;
    NSString *over = [NSString stringWithFormat:@"%s@:@", @encode(NSDragOperation)];
    class_replaceMethod(v.class, @selector(draggingEntered:), (IMP)drag_over, over.UTF8String);
    class_replaceMethod(v.class, @selector(draggingUpdated:), (IMP)drag_over, over.UTF8String);
    class_replaceMethod(v.class, @selector(performDragOperation:), (IMP)drag_drop, "c@:@");
    [v registerForDraggedTypes:@[ NSPasteboardTypeFileURL ]];
}

// `pkg/ui` lets its content run under a title bar that shows nothing. This gives the window the usual one, above the content,
// which keeps its size as far as the screen has room.
void studio_title_bar(void) {
    NSWindow *w = NSApp.mainWindow ?: NSApp.windows.firstObject;
    if (!w || !(w.styleMask & NSWindowStyleMaskFullSizeContentView)) return;
    NSRect inside = [w contentRectForFrameRect:w.frame];
    w.styleMask &= ~NSWindowStyleMaskFullSizeContentView;
    w.titlebarAppearsTransparent = NO;
    w.titleVisibility = NSWindowTitleVisible;
    [w setFrame:[w constrainFrameRect:[w frameRectForContentRect:inside] toScreen:w.screen] display:YES];
}

// The file whose icon stands by the title, none if empty, and whether the close button shows that it was changed.
void studio_title_file(const uint8_t *path, uint64_t n, uint64_t changed) {
    @autoreleasepool {
        NSWindow *w = NSApp.mainWindow ?: NSApp.windows.firstObject;
        w.representedFilename = str(path, n);
        w.documentEdited = changed != 0;
    }
}

void studio_full_screen(void) { [(NSApp.keyWindow ?: NSApp.mainWindow) toggleFullScreen:nil]; }

// Writes the folder holding the app's resources (the bundle's, or the binary's own); returns its length.
uint64_t studio_resources(uint8_t *out, uint64_t cap) {
    NSData *d = [NSBundle.mainBundle.resourcePath dataUsingEncoding:NSUTF8StringEncoding];
    if (d.length > cap) return 0;
    memcpy(out, d.bytes, d.length);
    return d.length;
}
