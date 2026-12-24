// MIDI input: the keys of one device go to the app as messages, and so do the names of the devices there are.
// Everything happens on a queue of its own, because the first call starts the system's MIDI server.
#import <CoreMIDI/CoreMIDI.h>
#import <Foundation/Foundation.h>
#include "post.h"

static dispatch_queue_t g_line;
static MIDIClientRef g_client;
static MIDIPortRef g_port;
static MIDIEndpointRef g_source;
static bool g_on;
static NSString *g_wanted;

static NSString *id_of(MIDIEndpointRef source) {
    SInt32 n = 0;
    return MIDIObjectGetIntegerProperty(source, kMIDIPropertyUniqueID, &n) ? nil : [NSString stringWithFormat:@"%d", (int)n];
}

// Listens to the wanted device, else keeps the one it has, else takes the first; to none if that is wanted or input is off.
static void settle(void) {
    NSMutableArray<NSString *> *rows = [NSMutableArray array];
    MIDIEndpointRef first = 0, wanted = 0, same = 0;
    for (ItemCount i = 0; i < MIDIGetNumberOfSources(); i++) {
        MIDIEndpointRef source = MIDIGetSource(i);
        NSString *name = nil, *number = source ? id_of(source) : nil;
        CFStringRef got = NULL;
        if (!number || MIDIObjectGetStringProperty(source, kMIDIPropertyDisplayName, &got) || !got) continue;
        name = [(__bridge_transfer NSString *)got stringByReplacingOccurrencesOfString:@"\n" withString:@" "];
        [rows addObject:[NSString stringWithFormat:@"%@\t%@", number, name]];
        if (!first) first = source;
        if ([number isEqual:g_wanted]) wanted = source;
        if (source == g_source) same = source;
    }
    MIDIEndpointRef next = wanted ? wanted : same ? same : first;
    if (!g_on || [g_wanted isEqual:@"none"]) next = 0;
    if (next != g_source) {
        if (g_source) MIDIPortDisconnectSource(g_port, g_source);
        g_source = next && !MIDIPortConnectSource(g_port, next, NULL) ? next : 0;
    }
    NSData *d = [[rows componentsJoinedByString:@"\n"] dataUsingEncoding:NSUTF8StringEncoding];
    studio_post(MSG_DEVICES, d.bytes, d.length);
}

// Collects a system exclusive message, which comes six bytes at a time, and hands on those for tape machines.
static void collect(uint32_t w0, uint32_t w1) {
    static uint8_t held[64];
    static size_t n;
    static bool open;
    uint8_t part = (w0 >> 20) & 0xf, count = (w0 >> 16) & 0xf;
    if (part <= 1) { n = 0; open = true; }
    if (!open || count > 6) { open = false; return; }
    const uint8_t bytes[6] = { w0 >> 8, w0, w1 >> 24, w1 >> 16, w1 >> 8, w1 };
    if (n + count > sizeof held) { open = false; return; }
    for (uint8_t i = 0; i < count; i++) held[n++] = bytes[i];
    if (part != 0 && part != 3) return;
    open = false;
    if (n >= 4 && held[0] == 0x7f && held[2] == 0x06) studio_post(MSG_MACHINE, held, n);
}

static void receive(const MIDIEventList *list) {
    const MIDIEventPacket *packet = &list->packet[0];
    // Words of a message by its type, the first four bits.
    static const uint8_t words[16] = { 1, 1, 1, 2, 2, 4, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4 };
    for (UInt32 i = 0; i < list->numPackets; i++, packet = MIDIEventPacketNext(packet)) {
        for (UInt32 at = 0; at < packet->wordCount; at += words[packet->words[at] >> 28]) {
            uint32_t w = packet->words[at];
            uint8_t type = w >> 28, op = (w >> 20) & 0xf;
            if (type == 3 && at + 1 < packet->wordCount) collect(w, packet->words[at + 1]);
            if (type != 2) continue;
            if (op == 0xb) {
                uint8_t dial[2] = { (w >> 8) & 0x7f, w & 0x7f };
                studio_post(MSG_CONTROL, dial, 2);
            }
            if (op != 8 && op != 9) continue;
            // A key struck without force is let go.
            uint8_t key[2] = { (w >> 8) & 0x7f, op == 9 ? w & 0x7f : 0 };
            studio_post(MSG_KEY, key, 2);
        }
    }
}

// Turns input on or off. `device` is the unique id of the one wanted, "none", or empty for any.
void studio_midi(uint64_t on, const uint8_t *device, uint64_t len) {
    NSString *wanted = [[NSString alloc] initWithBytes:device length:len encoding:NSUTF8StringEncoding];
    static dispatch_once_t once;
    dispatch_once(&once, ^{ g_line = dispatch_queue_create("studio.midi", DISPATCH_QUEUE_SERIAL); });
    dispatch_async(g_line, ^{
        g_on = on != 0;
        g_wanted = wanted;
        if (!g_client) {
            if (!g_on) return;
            OSStatus bad = MIDIClientCreateWithBlock(CFSTR("Muse"), &g_client, ^(const MIDINotification *note) {
                if (note->messageID == kMIDIMsgSetupChanged) dispatch_async(g_line, ^{ settle(); });
            });
            if (bad) { g_client = 0; return; }
            bad = MIDIInputPortCreateWithProtocol(g_client, CFSTR("Keys"), kMIDIProtocol_1_0, &g_port, ^(const MIDIEventList *list, void *from) {
                (void)from;
                receive(list);
            });
            if (bad) { MIDIClientDispose(g_client); g_client = 0; return; }
        }
        settle();
    });
}
