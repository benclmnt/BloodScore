// Font shaping and outlines from CoreText, and the Metal pass that draws a score's pages into a texture
// `pkg/ui` shows. Everything runs on the UI thread.
#import <AppKit/AppKit.h>
#import <CoreText/CoreText.h>
#import <Metal/Metal.h>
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
    @autoreleasepool {
        NSURL *root = [NSURL fileURLWithPath:utf8(dir, len) isDirectory:YES];
        NSMutableArray<NSURL *> *files = [NSMutableArray array];
        for (NSURL *f in [NSFileManager.defaultManager contentsOfDirectoryAtURL:root includingPropertiesForKeys:nil options:0 error:nil])
            if ([@[ @"otf", @"ttf" ] containsObject:f.pathExtension.lowercaseString]) [files addObject:f];
        CTFontManagerRegisterFontURLs((__bridge CFArrayRef)files, kCTFontManagerScopeProcess, true, NULL);
        return files.count;
    }
}

uint32_t studio_ink_font(const uint8_t *family, uint64_t len, uint64_t bold, uint64_t italic) {
    @autoreleasepool {
        CTFontSymbolicTraits traits = (bold ? kCTFontTraitBold : 0) | (italic ? kCTFontTraitItalic : 0);
        NSDictionary *want = @{ (id)kCTFontFamilyNameAttribute : utf8(family, len),
                                (id)kCTFontTraitsAttribute : @{ (id)kCTFontSymbolicTrait : @(traits) } };
        CTFontDescriptorRef d = CTFontDescriptorCreateWithAttributes((__bridge CFDictionaryRef)want);
        CTFontRef font = CTFontCreateWithFontDescriptor(d, 1000, NULL);
        CFRelease(d);
        uint32_t num = font_id(font);
        CFRelease(font);
        return num;
    }
}

uint64_t studio_ink_shape(uint32_t font, const uint8_t *text, uint64_t len, uint32_t *out, uint64_t cap) {
    if (font >= g_fonts.count) return 0;
    @autoreleasepool {
        NSDictionary *attrs = @{ (id)kCTFontAttributeName : g_fonts[font] };
        CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)[[NSAttributedString alloc] initWithString:utf8(text, len) attributes:attrs]);
        uint64_t total = 0;
        for (id r in (__bridge NSArray *)CTLineGetGlyphRuns(line)) {
            CTRunRef run = (__bridge CTRunRef)r;
            CTFontRef used = (__bridge CTFontRef)((__bridge NSDictionary *)CTRunGetAttributes(run))[(id)kCTFontAttributeName];
            uint32_t num = font_id(used);
            for (CFIndex i = 0; i < CTRunGetGlyphCount(run); i++, total++) {
                if (total * 4 + 4 > cap) continue;
                CGGlyph glyph;
                CGPoint at;
                CTRunGetGlyphs(run, CFRangeMake(i, 1), &glyph);
                CTRunGetPositions(run, CFRangeMake(i, 1), &at);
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
    if (font >= g_fonts.count) return 0;
    CGPathRef path = CTFontCreatePathForGlyph((__bridge CTFontRef)g_fonts[font], (CGGlyph)glyph, NULL);
    if (!path) return 0;
    Floats f = { out, cap, 0 };
    CGPathApply(path, &f, add_element);
    CGPathRelease(path);
    return f.n;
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
}
@end
@implementation StudioPage
@end

static id<MTLDevice> g_dev;
static id<MTLCommandQueue> g_commands;
static id<MTLRenderPipelineState> g_pipe_state;
static id<MTLBuffer> g_glyphs;
static NSMutableDictionary<NSNumber *, StudioPage *> *g_pages;
// Textures take turns, so none is drawn into while a window frame that shows it is on the GPU.
enum { TARGETS = 3 };
static id<MTLTexture> g_targets[TARGETS], g_views[TARGETS];
static uint32_t g_turn;
static uint32_t g_gpu_us;
static NSData *g_last;          // the arguments of the last render
static bool g_changed = true;   // a page or glyph changed since then

static bool start_gpu(void) {
    if (g_pipe_state) return true;
    g_dev = MTLCreateSystemDefaultDevice();
    if (!g_dev) return false;
    g_commands = [g_dev newCommandQueue];
    g_pages = g_pages ?: [NSMutableDictionary dictionary];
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

static id<MTLBuffer> buffer(const void *p, uint64_t len) {
    // An empty buffer is not allowed, and an unused binding still needs one.
    return len ? [g_dev newBufferWithBytes:p length:len options:MTLResourceStorageModeShared]
               : [g_dev newBufferWithLength:16 options:MTLResourceStorageModeShared];
}

void studio_ink_glyphs(const uint32_t *words, uint64_t n) {
    if (!start_gpu()) return;
    g_glyphs = buffer(words, n * 4);
    g_changed = true;
}

void studio_ink_page(uint64_t num, const Mark *marks, uint64_t n, const uint32_t *words, uint64_t word_count) {
    if (!start_gpu()) return;
    StudioPage *p = [StudioPage new];
    p->marks = buffer(marks, n * sizeof(Mark));
    p->words = buffer(words, word_count * 4);
    p->count = n;
    g_pages[@(num)] = p;
    g_changed = true;
}

void studio_ink_tint(uint64_t num, uint64_t first, uint64_t count, uint32_t color) {
    StudioPage *p = g_pages[@(num)];
    if (!p || first + count > p->count) return;
    Mark *marks = p->marks.contents;   // no render is under way: each one is waited for
    for (uint64_t i = first; i < first + count; i++) marks[i].color = color;
    g_changed = true;
}

void studio_ink_drop(uint64_t num) {
    [g_pages removeObjectForKey:@(num)];
    g_changed = true;
}

// Makes the textures `w` by `h`; false when that fails.
uint32_t studio_ink_resize(uint32_t w, uint32_t h) {
    if (!w || !h || !start_gpu()) return 0;
    MTLTextureDescriptor *d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead | MTLTextureUsagePixelFormatView;
    d.storageMode = MTLStorageModePrivate;
    for (int i = 0; i < TARGETS; i++) {
        g_targets[i] = [g_dev newTextureWithDescriptor:d];
        g_views[i] = [g_targets[i] newTextureViewWithPixelFormat:MTLPixelFormatBGRA8Unorm_sRGB];
        if (!g_views[i]) return 0;
    }
    g_changed = true;
    return 1;
}

// The texture shown at slot `slot` (from 1) as the pointer `ui.Window.bind_external` takes.
uint64_t studio_ink_target(uint32_t slot) {
    return slot >= 1 && slot <= TARGETS ? (uint64_t)(uintptr_t)(__bridge void *)g_views[slot - 1] : 0;
}

// Microseconds the GPU spent on the last render, once.
uint32_t studio_ink_gpu_us(void) {
    uint32_t us = g_gpu_us;
    g_gpu_us = 0;
    return us;
}

static void draw(id<MTLRenderCommandEncoder> enc, Place place, id<MTLBuffer> marks, id<MTLBuffer> words, NSUInteger count) {
    if (!count) return;
    [enc setVertexBuffer:marks offset:0 atIndex:0];
    [enc setVertexBytes:&place length:sizeof place atIndex:1];
    [enc setVertexBuffer:words offset:0 atIndex:2];
    [enc setFragmentBuffer:words offset:0 atIndex:2];
    [enc drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:4 instanceCount:count];
}

// Colours: behind the pages, paper. Returns the slot that shows the result: the last one if nothing changed,
// 0 on failure.
uint32_t studio_ink_render(float scale, const uint32_t *colors, uint64_t color_len,
                           const uint64_t *ids, uint64_t id_len, const float *places, uint64_t place_len,
                           const Mark *over, uint64_t over_len) {
    if (color_len < 2 || place_len < id_len * 4 || !g_views[0]) return 0;
    @autoreleasepool {
        NSMutableData *now = [NSMutableData dataWithBytes:&scale length:4];
        [now appendBytes:colors length:8];
        [now appendBytes:ids length:id_len * 8];
        [now appendBytes:places length:place_len * 4];
        if (over_len) [now appendBytes:over length:over_len * sizeof(Mark)];
        if (!g_changed && [now isEqualToData:g_last]) return g_turn + 1;
        g_turn = (g_turn + 1) % TARGETS;
        id<MTLTexture> target = g_targets[g_turn];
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
        for (uint64_t i = 0; i < id_len; i++) {
            const float *r = places + i * 4;
            Mark paper = { r[0], r[1] + r[3] / 2, r[0] + r[2], r[1] + r[3] / 2, r[3], 0, 0, colors[1] };
            Place whole = { { 0, 0 }, { w, h }, 1, 0 };
            draw(enc, whole, buffer(&paper, sizeof paper), none, 1);
            StudioPage *p = g_pages[@(ids[i])];
            if (p) draw(enc, (Place){ { r[0], r[1] }, { w, h }, scale, 0 }, p->marks, p->words, p->count);
        }
        if (over_len) draw(enc, (Place){ { 0, 0 }, { w, h }, 1, 0 }, buffer(over, over_len * sizeof(Mark)), none, over_len);
        [enc endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];   // the window's queue samples the texture next
        g_last = now;
        g_changed = false;
        g_gpu_us = (uint32_t)((cmd.GPUEndTime - cmd.GPUStartTime) * 1e6);
        return cmd.status == MTLCommandBufferStatusCompleted ? g_turn + 1 : 0;
    }
}
