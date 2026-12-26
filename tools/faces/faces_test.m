// SPDX-License-Identifier: MIT
// What the app's fonts draw, printed as numbers: built as it is, and with BROKEN, where macOS makes no font of ours available, as
// can happen while nobody is logged in. `run.sh` compares the two.
#import <AppKit/AppKit.h>
#import <CoreText/CoreText.h>
#include <dlfcn.h>
#ifdef BROKEN
#define CTFontManagerRegisterFontURLs(files, scope, enabled, done) ((void)0)
#define dlsym(from, name) NULL   // so the interface's faces come from no URL
#endif
#if BROKEN == 2
#define CTFontManagerCreateFontDescriptorFromData(bytes) NULL
#endif
#include "faces_mac.m"
#include "ink_mac.m"

static void print_text(uint32_t font, const char *family, uint32_t style, NSString *text) {
    static float path[65536];
    uint32_t run[400];
    uint64_t n = studio_ink_shape(font, (const uint8_t *)text.UTF8String, strlen(text.UTF8String), run, 400);
    for (uint64_t i = 0; i < n && i < 100; i++) {
        uint32_t *g = run + i * 4;
        uint64_t len = studio_ink_outline(g[0], g[1], path, 65536);
        uint32_t sum = 5381;
        for (uint64_t k = 0; k < len * 4 && k < sizeof path; k++) sum = sum * 33 + ((uint8_t *)path)[k];
        NSString *name = CFBridgingRelease(CTFontCopyPostScriptName((__bridge CTFontRef)g_fonts[g[0]]));
        printf("%s/%u %s: %s %u %08x %08x %llu %08x\n", family, style, text.UTF8String, name.UTF8String, g[1], g[2], g[3], len, sum);
    }
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    @autoreleasepool {
        for (int i = 1; i < 3; i++) studio_ink_fonts((const uint8_t *)argv[i], strlen(argv[i]));
        const char *families[] = { "Leland", "Leland Text", "Bravura", "Bravura Text", "MusescoreIcon", "Edwin", "FreeSans", "FreeSerif",
            "Gootville", "Gootville Text", "MScore", "MScore Text", "MuseJazz", "MuseJazz Text", "Petaluma", "Petaluma Text", "Petaluma Script",
            "Campania", "Finale Maestro", "Finale Maestro Text", "Finale Broadway", "Finale Broadway Text", "MScoreBC", "MScoreTabulature" };
        NSArray<NSString *> *texts = @[ @"\uE050", @"\uE0A4", @"\uE262\uE0A3", @"\uE520", @"\uE4C0", @"\uEF55", @"Allegro fi AV 12", @"\u00e9" ];
        for (size_t f = 0; f < sizeof families / sizeof *families; f++)
            for (uint32_t style = 0; style < 4; style++) {
                uint32_t font = studio_ink_font((const uint8_t *)families[f], strlen(families[f]), style & 1, style >> 1);
                for (NSString *t in texts) print_text(font, families[f], style, t);
            }
        const char *faces[] = { "MusescoreIcon.ttf", "Leland.otf", "Edwin-Roman.otf", "Edwin-Italic.otf", "Bravura.otf" };
        for (int i = 0; i < 5; i++) {
            NSURL *file = [[NSURL fileURLWithPath:@(argv[i ? 1 : 2])] URLByAppendingPathComponent:@(faces[i])];
            CFArrayRef found = CTFontManagerCreateFontDescriptorsFromURL((__bridge CFURLRef)file);
            printf("%s: %d\n", faces[i], found && CFArrayGetCount(found) && descriptor_draws(CFArrayGetValueAtIndex(found, 0)));
        }
        printf("boxes: %llu\n", studio_boxes());
    }
    return 0;
}
