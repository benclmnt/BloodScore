// SPDX-License-Identifier: MIT
// Our own fonts, also where macOS doesn't know them. Registering them takes services of a login session: while nobody is logged in
// that can fail, and then every sign of music and every icon is a box with a question mark. Fonts made from the bytes of their
// files need no service. They are only made if the usual way gave something else, so nothing changes for people who are logged in.
#include "faces.h"
#include <dlfcn.h>
#include <stdint.h>

static NSMutableArray<NSURL *> *g_files;   // of all folders, in the order of their names
static NSArray *g_own;                     // CTFonts made from them, once one was needed
static uint64_t g_boxes;

bool faces_is_box(CTFontRef font) {
    NSString *name = CFBridgingRelease(CTFontCopyPostScriptName(font));
    return [name hasSuffix:@"LastResort"];
}

// How many characters a box stood in for so far, and faces of the interface that could not be had.
uint64_t studio_boxes(void) { return g_boxes; }

bool faces_draws(CTFontRef font) {
    if (!font) return false;
    // A character it has: a letter, or one of those that signs of music and icons are.
    UniChar c = 'A';
    CGGlyph glyph = 0;
    if (!CTFontGetGlyphsForCharacters(font, &c, &glyph, 1))
        for (c = 0xE000; c < 0xF900 && !CTFontGetGlyphsForCharacters(font, &c, &glyph, 1); c++) {}
    if (c == 0xF900) return false;
    NSAttributedString *text = [[NSAttributedString alloc] initWithString:[NSString stringWithCharacters:&c length:1]
                                                               attributes:@{ (id)kCTFontAttributeName : (__bridge id)font }];
    CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)text);
    NSArray *runs = (__bridge NSArray *)CTLineGetGlyphRuns(line);
    bool same = false;
    if (runs.count) {
        CTFontRef used = (__bridge CTFontRef)((__bridge NSDictionary *)CTRunGetAttributes((__bridge CTRunRef)runs[0]))[(id)kCTFontAttributeName];
        NSString *a = CFBridgingRelease(CTFontCopyPostScriptName(used)), *b = CFBridgingRelease(CTFontCopyPostScriptName(font));
        same = [a isEqualToString:b] && ![a hasSuffix:@"LastResort"];
    }
    CFRelease(line);
    return same;
}

static bool descriptor_draws(CTFontDescriptorRef d) {
    CTFontRef font = d ? CTFontCreateWithFontDescriptor(d, 20, NULL) : NULL;
    bool ok = faces_draws(font);
    if (font) CFRelease(font);
    return ok;
}

// A font from the bytes of its file.
static CTFontRef font_of_file(NSURL *file, CGFloat size) {
    NSData *bytes = [NSData dataWithContentsOfURL:file];
    if (!bytes) return NULL;
    CGDataProviderRef data = CGDataProviderCreateWithCFData((__bridge CFDataRef)bytes);
    CGFontRef plain = CGFontCreateWithDataProvider(data);
    CGDataProviderRelease(data);
    if (!plain) return NULL;
    CTFontRef font = CTFontCreateWithGraphicsFont(plain, size, NULL, NULL);
    CGFontRelease(plain);
    return font;
}

// `ui` loads the faces of the interface with this function of CoreText (`WindowHost.font`), and has no other way to be given a font.
// Its calls come here, as a program's own symbols go before those of libraries.
CFArrayRef CTFontManagerCreateFontDescriptorsFromURL(CFURLRef file) {
    static CFArrayRef (*usual)(CFURLRef);
    if (!usual) usual = (CFArrayRef(*)(CFURLRef))dlsym(RTLD_NEXT, "CTFontManagerCreateFontDescriptorsFromURL");
    CFArrayRef found = usual ? usual(file) : NULL;
    @autoreleasepool {
        if (found && CFArrayGetCount(found) && descriptor_draws(CFArrayGetValueAtIndex(found, 0))) return found;
        NSData *bytes = [NSData dataWithContentsOfURL:(__bridge NSURL *)file];
        if (!bytes) return found;
        CTFontDescriptorRef d = CTFontManagerCreateFontDescriptorFromData((__bridge CFDataRef)bytes);
        if (!descriptor_draws(d)) {
            if (d) CFRelease(d);
            CTFontRef font = font_of_file((__bridge NSURL *)file, 20);
            d = font ? CTFontCopyFontDescriptor(font) : NULL;
            if (font) CFRelease(font);
        }
        if (!descriptor_draws(d)) {
            g_boxes++;
            if (d) CFRelease(d);
            return found;
        }
        if (found) CFRelease(found);
        return CFBridgingRetain(@[ CFBridgingRelease(d) ]);
    }
}

NSUInteger faces_add(NSURL *folder) {
    NSArray<NSURL *> *all = [NSFileManager.defaultManager contentsOfDirectoryAtURL:folder includingPropertiesForKeys:nil options:0 error:nil];
    all = [all sortedArrayUsingComparator:^(NSURL *a, NSURL *b) { return [a.path compare:b.path]; }];
    NSMutableArray<NSURL *> *files = [NSMutableArray array];
    for (NSURL *f in all) if ([@[ @"otf", @"ttf" ] containsObject:f.pathExtension.lowercaseString]) [files addObject:f];
    CTFontManagerRegisterFontURLs((__bridge CFArrayRef)files, kCTFontManagerScopeProcess, true, NULL);
    if (!g_files) g_files = [NSMutableArray array];
    [g_files addObjectsFromArray:files];
    g_own = nil;
    return files.count;
}

static NSArray *own_fonts(void) {
    if (g_own) return g_own;
    NSMutableArray *own = [NSMutableArray array];
    for (NSURL *f in g_files) {
        CTFontRef font = font_of_file(f, 1000);
        if (font) [own addObject:CFBridgingRelease(font)];
    }
    return g_own = own;
}

CTFontRef faces_make(NSString *family, CTFontSymbolicTraits traits) {
    id best = nil;
    for (id f in own_fonts()) {
        NSString *name = CFBridgingRelease(CTFontCopyFamilyName((__bridge CTFontRef)f));
        if ([name caseInsensitiveCompare:family] != NSOrderedSame) continue;
        CTFontSymbolicTraits has = CTFontGetSymbolicTraits((__bridge CTFontRef)f) & (kCTFontTraitBold | kCTFontTraitItalic);
        if (!best || has == traits) best = f;
    }
    return best ? CFRetain((__bridge CFTypeRef)best) : NULL;
}

CTFontRef faces_with(NSString *text, CFIndex at, CGGlyph *glyph) {
    NSRange r = [text rangeOfComposedCharacterSequenceAtIndex:(NSUInteger)at];
    unichar c[2];
    CGGlyph g[2] = { 0, 0 };
    if (r.length <= 2) {
        [text getCharacters:c range:r];
        for (id f in own_fonts())
            if (CTFontGetGlyphsForCharacters((__bridge CTFontRef)f, c, g, (CFIndex)r.length)) { *glyph = g[0]; return (__bridge CTFontRef)f; }
    }
    g_boxes++;
    return NULL;
}
