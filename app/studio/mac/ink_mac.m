// SPDX-License-Identifier: MIT
// Font shaping and outlines from CoreText, and the Metal pass that draws a score's pages into a texture
// `pkg/ui` shows. Everything runs on the UI thread. That has no pool of its own between events: what touches objects opens one,
// or all it ever let go of stays.
#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#include "faces.h"
#include <stdint.h>
#include <stdlib.h>

// ---- fonts ----

static NSMutableArray *g_fonts;                                   // CTFont at size 1000, by id
static NSMutableDictionary<NSString *, NSNumber *> *g_font_ids;   // by PostScript name

static NSString *utf8(const uint8_t *p, uint64_t n) {
    return [[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding] ?: @"";
}

static uint32_t font_id(CTFontRef font) {
    NSString *name = CFBridgingRelease(CTFontCopyPostScriptName(font));
    NSNumber *known = g_font_ids[name];
    if (known) return known.unsignedIntValue;
    if (!g_fonts) {
        g_fonts = [NSMutableArray array];
        g_font_ids = [NSMutableDictionary dictionary];
    }
    [g_fonts addObject:(__bridge id)font];
    g_font_ids[name] = @(g_fonts.count - 1);
    return (uint32_t)g_fonts.count - 1;
}

uint64_t studio_ink_fonts(const uint8_t *dir, uint64_t len) {
    @autoreleasepool { return faces_add([NSURL fileURLWithPath:utf8(dir, len) isDirectory:YES]); }
}

uint32_t studio_ink_font(const uint8_t *family, uint64_t len, uint64_t bold, uint64_t italic) {
    @autoreleasepool {
        CTFontSymbolicTraits traits = (bold ? kCTFontTraitBold : 0) | (italic ? kCTFontTraitItalic : 0);
        NSString *name = utf8(family, len);
        NSDictionary *want = @{ (id)kCTFontFamilyNameAttribute : name,
                                (id)kCTFontTraitsAttribute : @{ (id)kCTFontSymbolicTrait : @(traits) } };
        CTFontDescriptorRef d = CTFontDescriptorCreateWithAttributes((__bridge CFDictionaryRef)want);
        CTFontRef font = CTFontCreateWithFontDescriptor(d, 1000, NULL);
        CFRelease(d);
        NSString *got = CFBridgingRelease(CTFontCopyFamilyName(font));
        CTFontRef own = [got caseInsensitiveCompare:name] == NSOrderedSame && faces_draws(font) ? NULL : faces_make(name, traits);
        if (own) {
            CFRelease(font);
            font = own;
        }
        uint32_t num = font_id(font);
        CFRelease(font);
        return num;
    }
}

uint64_t studio_ink_shape(uint32_t font, const uint8_t *text, uint64_t len, uint32_t *out, uint64_t cap) {
    if (font >= g_fonts.count) return 0;
    @autoreleasepool {
        NSDictionary *attrs = @{ (id)kCTFontAttributeName : g_fonts[font] };
        NSString *words = utf8(text, len);
        CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)[[NSAttributedString alloc] initWithString:words attributes:attrs]);
        uint64_t total = 0;
        for (id r in (__bridge NSArray *)CTLineGetGlyphRuns(line)) {
            CTRunRef run = (__bridge CTRunRef)r;
            CTFontRef used = (__bridge CTFontRef)((__bridge NSDictionary *)CTRunGetAttributes(run))[(id)kCTFontAttributeName];
            uint32_t num = font_id(used);
            bool boxes = faces_is_box(used);
            for (CFIndex i = 0; i < CTRunGetGlyphCount(run); i++, total++) {
                if (total * 4 + 4 > cap) continue;
                CGGlyph glyph;
                CGPoint at;
                CTRunGetGlyphs(run, CFRangeMake(i, 1), &glyph);
                CTRunGetPositions(run, CFRangeMake(i, 1), &at);
                if (boxes) {
                    CFIndex from;
                    CTRunGetStringIndices(run, CFRangeMake(i, 1), &from);
                    CTFontRef own = faces_with(words, from, &glyph);
                    num = font_id(own ?: used);
                }
                float x = (float)(at.x / 1000), y = (float)(-at.y / 1000);
                out[total * 4] = num;
                out[total * 4 + 1] = glyph;
                memcpy(&out[total * 4 + 2], &x, 4);
                memcpy(&out[total * 4 + 3], &y, 4);
            }
        }
        CFRelease(line);
        return total;
    }
}

typedef struct { float *out; uint64_t cap, n; } Floats;

static void add_element(void *info, const CGPathElement *e) {
    static const int points[] = { 1, 1, 2, 3, 0 };   // move, line, quad, cubic, close: our kinds are CGPath's
    Floats *f = info;
    float v[7] = { (float)e->type };
    int n = 1;
    for (int i = 0; i < points[e->type]; i++) {
        v[n++] = (float)(e->points[i].x / 1000);
        v[n++] = (float)(-e->points[i].y / 1000);
    }
    if (f->n + (uint64_t)n <= f->cap) memcpy(f->out + f->n, v, sizeof(float) * (size_t)n);
    f->n += (uint64_t)n;
}

uint64_t studio_ink_outline(uint32_t font, uint32_t glyph, float *out, uint64_t cap) {
    @autoreleasepool {
        if (font >= g_fonts.count) return 0;
        CGPathRef path = CTFontCreatePathForGlyph((__bridge CTFontRef)g_fonts[font], (CGGlyph)glyph, NULL);
        if (!path) return 0;
        Floats f = { out, cap, 0 };
        CGPathApply(path, &f, add_element);
        CGPathRelease(path);
        return f.n;
    }
}

// ---- drawing ----

static const char *INK_SRC =
#include "ink.metal.inc"
    ;

typedef struct { float x, y, u, v, b; uint32_t kind, shape, color; } Mark;   // `Mark` in ink.blood
typedef struct { float at[2], size[2], scale; float pad; } Place;            // `Place` in ink.metal.inc

@interface StudioPage : NSObject {
  @public
    id<MTLBuffer> marks, words;
    NSUInteger count;
    NSData *pictures;   // which marks are pictures, as uint32_t
}
@end
@implementation StudioPage
@end

static id<MTLDevice> g_dev;
static id<MTLCommandQueue> g_commands;
static id<MTLRenderPipelineState> g_pipe_state;
static id<MTLBuffer> g_glyphs;
static NSMutableDictionary<NSNumber *, StudioPage *> *g_pages;
static NSMutableDictionary<NSNumber *, id<MTLTexture>> *g_pictures;
enum { PICTURE = 6, TILES = 7, MOST_PIXELS = 16384 };
// Textures take turns, so none is drawn into while a window frame that shows it is on the GPU.
enum { TARGETS = 3, SHEETS = 2 };
// What pages are drawn into: the score view, and the navigator.
static struct {
    __strong id<MTLTexture> targets[TARGETS], views[TARGETS];
    uint32_t turn;
    __strong NSData *last;   // the arguments of the last render
    uint64_t seen;           // `g_changes` then
    __strong id<MTLCommandBuffer> under_way;   // the render to wait for
} g_sheets[SHEETS];
static uint64_t g_changes = 1;   // counts changes of pages and glyphs
static uint32_t g_gpu_us;

static bool start_gpu(void) {
    if (g_pipe_state) return true;
    g_dev = MTLCreateSystemDefaultDevice();
    if (!g_dev) return false;
    g_commands = [g_dev newCommandQueue];
    g_pages = g_pages ?: [NSMutableDictionary dictionary];
    g_pictures = g_pictures ?: [NSMutableDictionary dictionary];
    NSError *err = nil;
    id<MTLLibrary> lib = [g_dev newLibraryWithSource:@(INK_SRC) options:nil error:&err];
    if (!lib) { NSLog(@"studio: %@", err); return false; }
    MTLRenderPipelineDescriptor *d = [MTLRenderPipelineDescriptor new];
    d.vertexFunction = [lib newFunctionWithName:@"ink_vertex"];
    d.fragmentFunction = [lib newFunctionWithName:@"ink_fragment"];
    // Blends encoded values, as Qt does: linear blending would thin out dark lines.
    MTLRenderPipelineColorAttachmentDescriptor *c = d.colorAttachments[0];
    c.pixelFormat = MTLPixelFormatBGRA8Unorm;
    c.blendingEnabled = YES;
    c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
    c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    g_pipe_state = [g_dev newRenderPipelineStateWithDescriptor:d error:&err];
    if (!g_pipe_state) NSLog(@"studio: %@", err);
    return g_pipe_state != nil;
}

uint32_t studio_ink_ready(void) {
    @autoreleasepool { return start_gpu(); }
}

static id<MTLBuffer> buffer(const void *p, uint64_t len) {
    // An empty buffer is not allowed, and an unused binding still needs one.
    return len ? [g_dev newBufferWithBytes:p length:len options:MTLResourceStorageModeShared]
               : [g_dev newBufferWithLength:16 options:MTLResourceStorageModeShared];
}

void studio_ink_glyphs(const uint32_t *words, uint64_t n) {
    @autoreleasepool {
        if (!start_gpu()) return;
        g_glyphs = buffer(words, n * 4);
        g_changes++;
    }
}

void studio_ink_page(uint64_t num, const Mark *marks, uint64_t n, const uint32_t *words, uint64_t word_count) {
    @autoreleasepool {
        if (!start_gpu()) return;
        StudioPage *p = [StudioPage new];
        p->marks = buffer(marks, n * sizeof(Mark));
        p->words = buffer(words, word_count * 4);
        p->count = n;
        NSMutableData *pictures = [NSMutableData data];
        for (uint32_t i = 0; i < n; i++) if (marks[i].kind == PICTURE) [pictures appendBytes:&i length:4];
        p->pictures = pictures;
        g_pages[@(num)] = p;
        g_changes++;
    }
}

void studio_ink_picture(uint64_t num, uint32_t w, uint32_t h, const uint8_t *rgba, uint64_t len) {
    if (!w || !h || w > MOST_PIXELS || h > MOST_PIXELS || len < (uint64_t)w * h * 4 || !start_gpu()) return;
    @autoreleasepool {
        // Colours times alpha, so what a transparent pixel hides doesn't show at its edges.
        NSMutableData *pixels = [NSMutableData dataWithBytes:rgba length:(NSUInteger)w * h * 4];
        uint8_t *p = pixels.mutableBytes;
        for (uint64_t i = 0; i < (uint64_t)w * h * 4; i += 4)
            if (p[i + 3] != 255) for (int c = 0; c < 3; c++) p[i + c] = (uint8_t)((p[i + c] * p[i + 3] + 127) / 255);
        MTLTextureDescriptor *d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:YES];
        id<MTLTexture> t = [g_dev newTextureWithDescriptor:d];
        if (!t) return;
        [t replaceRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:0 withBytes:p bytesPerRow:(NSUInteger)w * 4];
        if (d.mipmapLevelCount > 1) {
            id<MTLCommandBuffer> cmd = [g_commands commandBuffer];
            id<MTLBlitCommandEncoder> blit = [cmd blitCommandEncoder];
            [blit generateMipmapsForTexture:t];
            [blit endEncoding];
            [cmd commit];   // the queue draws pages after it
        }
        g_pictures[@(num)] = t;
        g_changes++;
    }
}

void studio_ink_tint(uint64_t num, uint64_t first, uint64_t count, uint32_t color) {
    @autoreleasepool {
        StudioPage *p = g_pages[@(num)];
        if (!p || first + count > p->count) return;
        Mark *marks = p->marks.contents;   // no render is under way: each frame settles its own
        for (uint64_t i = first; i < first + count; i++) marks[i].color = color;
        g_changes++;
    }
}

void studio_ink_drop(uint64_t num) {
    @autoreleasepool {
        [g_pages removeObjectForKey:@(num)];
        [g_pictures removeObjectForKey:@(num)];
        g_changes++;
    }
}

// Makes the textures `w` by `h`, or lets go of them if that is nothing; false when there are none after it.
uint32_t studio_ink_resize(uint32_t sheet, uint32_t w, uint32_t h) {
    @autoreleasepool {
        if (sheet >= SHEETS) return 0;
        if (!w || !h) {
            for (int i = 0; i < TARGETS; i++) g_sheets[sheet].targets[i] = g_sheets[sheet].views[i] = nil;
            g_sheets[sheet].last = nil;
            return 0;
        }
        if (!start_gpu()) return 0;
        MTLTextureDescriptor *d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead | MTLTextureUsagePixelFormatView;
        d.storageMode = MTLStorageModePrivate;
        for (int i = 0; i < TARGETS; i++) {
            g_sheets[sheet].targets[i] = [g_dev newTextureWithDescriptor:d];
            g_sheets[sheet].views[i] = [g_sheets[sheet].targets[i] newTextureViewWithPixelFormat:MTLPixelFormatBGRA8Unorm_sRGB];
            if (!g_sheets[sheet].views[i]) return 0;
        }
        g_sheets[sheet].seen = 0;
        return 1;
    }
}

// The texture shown at slot `slot` (from 1) as the pointer `ui.Window.bind_external` takes.
uint64_t studio_ink_target(uint32_t sheet, uint32_t slot) {
    @autoreleasepool {
        return sheet < SHEETS && slot >= 1 && slot <= TARGETS ? (uint64_t)(uintptr_t)(__bridge void *)g_sheets[sheet].views[slot - 1] : 0;
    }
}

// Microseconds the GPU spent on renders since the last call.
uint32_t studio_ink_gpu_us(void) {
    uint32_t us = g_gpu_us;
    g_gpu_us = 0;
    return us;
}

static void draw(id<MTLRenderCommandEncoder> enc, Place place, id<MTLBuffer> marks, id<MTLBuffer> words, NSUInteger first, NSUInteger count) {
    if (!count) return;
    [enc setVertexBuffer:marks offset:0 atIndex:0];
    [enc setVertexBytes:&place length:sizeof place atIndex:1];
    [enc setVertexBuffer:words offset:0 atIndex:2];
    [enc setFragmentBuffer:words offset:0 atIndex:2];
    [enc drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:count baseInstance:first];
}

// A page's marks in order, stopping at each picture to bind it. `num` is the page's: its tab is in the upper half.
static void draw_page(id<MTLRenderCommandEncoder> enc, Place place, StudioPage *p, uint64_t num) {
    const uint32_t *at = p->pictures.bytes;
    NSUInteger from = 0;
    for (NSUInteger i = 0; i < p->pictures.length / 4; i++) {
        draw(enc, place, p->marks, p->words, from, at[i] - from);
        from = at[i] + 1;
        id<MTLTexture> t = g_pictures[@((num >> 32 << 32) | ((const Mark *)p->marks.contents)[at[i]].shape)];
        if (!t) continue;
        [enc setFragmentTexture:t atIndex:0];
        draw(enc, place, p->marks, p->words, at[i], 1);
    }
    draw(enc, place, p->marks, p->words, from, p->count - from);
}

// Covers a rectangle, in pixels, with a picture over and over: `scale` pixels to one of its own, a corner at `at`.
static void draw_tiles(id<MTLRenderCommandEncoder> enc, uint64_t num, Place place, const float *r) {
    id<MTLTexture> t = num ? g_pictures[@(num)] : nil;
    if (!t || place.scale <= 0) return;
    float x = (r[0] - place.at[0]) / place.scale, y = (r[1] - place.at[1]) / place.scale;
    Mark tiles = { x, y, x + r[2] / place.scale, y + r[3] / place.scale, 0, TILES, 0, 0xffffffff };
    [enc setFragmentTexture:t atIndex:0];
    draw(enc, place, buffer(&tiles, sizeof tiles), buffer(NULL, 0), 0, 1);
}

// Colours: behind the pages, paper; so for the pictures over them. Returns the slot that shows the result once `studio_ink_settle`
// has run: the last one if nothing changed, 0 on failure.
uint32_t studio_ink_render(uint32_t sheet, float scale, float density, const float *corner, uint64_t corner_len,
                           const uint32_t *colors, uint64_t color_len, const uint64_t *tiles, uint64_t tile_len,
                           const uint64_t *ids, uint64_t id_len, const float *places, uint64_t place_len,
                           const Mark *over, uint64_t over_len) {
    if (sheet >= SHEETS || color_len < 2 || tile_len < 2 || corner_len < 2 || place_len < id_len * 7 || !g_sheets[sheet].views[0]) return 0;
    @autoreleasepool {
        NSMutableData *now = [NSMutableData dataWithBytes:&scale length:4];
        [now appendBytes:&density length:4];
        [now appendBytes:corner length:8];
        [now appendBytes:colors length:8];
        [now appendBytes:tiles length:16];
        [now appendBytes:ids length:id_len * 8];
        [now appendBytes:places length:place_len * 4];
        if (over_len) [now appendBytes:over length:over_len * sizeof(Mark)];
        if (g_sheets[sheet].seen == g_changes && [now isEqualToData:g_sheets[sheet].last]) return g_sheets[sheet].turn + 1;
        uint32_t turn = g_sheets[sheet].turn = (g_sheets[sheet].turn + 1) % TARGETS;
        id<MTLTexture> target = g_sheets[sheet].targets[turn];
        float w = (float)target.width, h = (float)target.height;
        MTLRenderPassDescriptor *pass = [MTLRenderPassDescriptor renderPassDescriptor];
        pass.colorAttachments[0].texture = target;
        pass.colorAttachments[0].loadAction = MTLLoadActionClear;
        pass.colorAttachments[0].storeAction = MTLStoreActionStore;
        uint32_t c = colors[0];
        pass.colorAttachments[0].clearColor = MTLClearColorMake((c & 255) / 255.0, (c >> 8 & 255) / 255.0, (c >> 16 & 255) / 255.0, 1);
        id<MTLCommandBuffer> cmd = [g_commands commandBuffer];
        id<MTLRenderCommandEncoder> enc = [cmd renderCommandEncoderWithDescriptor:pass];
        [enc setRenderPipelineState:g_pipe_state];
        if (!g_glyphs) g_glyphs = buffer(NULL, 0);
        [enc setVertexBuffer:g_glyphs offset:0 atIndex:3];
        [enc setFragmentBuffer:g_glyphs offset:0 atIndex:3];
        id<MTLBuffer> none = buffer(NULL, 0);
        draw_tiles(enc, tiles[0], (Place){ { corner[0], corner[1] }, { w, h }, density, 0 }, (float[4]){ 0, 0, w, h });
        for (uint64_t i = 0; i < id_len; i++) {
            const float *o = places + i * 7, *r = o + 2;
            float x0 = 0, y0 = 0, x1 = w, y1 = h;
            if (r[4]) {
                x0 = fminf(fmaxf(r[0], 0), w); y0 = fminf(fmaxf(r[1], 0), h);
                x1 = fminf(fmaxf(r[0] + r[2], 0), w); y1 = fminf(fmaxf(r[1] + r[3], 0), h);
                if (x1 <= x0 || y1 <= y0) continue;
            }
            [enc setScissorRect:(MTLScissorRect){ (NSUInteger)x0, (NSUInteger)y0, (NSUInteger)(x1 - x0), (NSUInteger)(y1 - y0) }];
            Mark paper = { r[0], r[1] + r[3] / 2, r[0] + r[2], r[1] + r[3] / 2, r[3], 0, 0, colors[1] };
            Place whole = { { 0, 0 }, { w, h }, 1, 0 };
            draw(enc, whole, buffer(&paper, sizeof paper), none, 0, 1);
            // The strips of an endless page have one picture.
            const float *from = r[4] ? corner : r;
            if (r[2] > 0) draw_tiles(enc, tiles[1], (Place){ { from[0], from[1] }, { w, h }, scale, 0 }, r);
            StudioPage *p = g_pages[@(ids[i])];
            if (p) draw_page(enc, (Place){ { o[0], o[1] }, { w, h }, scale, 0 }, p, ids[i]);
        }
        [enc setScissorRect:(MTLScissorRect){ 0, 0, target.width, target.height }];
        if (over_len) draw(enc, (Place){ { 0, 0 }, { w, h }, 1, 0 }, buffer(over, over_len * sizeof(Mark)), none, 0, over_len);
        [enc endEncoding];
        [cmd commit];
        g_sheets[sheet].under_way = cmd;
        g_sheets[sheet].last = now;
        g_sheets[sheet].seen = g_changes;
        return turn + 1;
    }
}

// Waits for the renders that are under way: before the window's queue samples their textures, and before marks change.
void studio_ink_settle(void) {
    @autoreleasepool {
        for (int i = 0; i < SHEETS; i++) {
            id<MTLCommandBuffer> cmd = g_sheets[i].under_way;
            if (!cmd) continue;
            g_sheets[i].under_way = nil;
            [cmd waitUntilCompleted];
            g_gpu_us += (uint32_t)((cmd.GPUEndTime - cmd.GPUStartTime) * 1e6);
            if (cmd.status != MTLCommandBufferStatusCompleted) g_sheets[i].last = nil;   // drawn again next time
        }
    }
}
