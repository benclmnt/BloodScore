// SPDX-License-Identifier: MIT
// MIDI input and output: the keys of one device go to the app as messages, and so do the names of the devices there are;
// what is played goes to another.
// Everything happens on a queue of its own, because the first call starts the system's MIDI server.
#import <CoreAudio/HostTime.h>
#import <CoreMIDI/CoreMIDI.h>
#import <Foundation/Foundation.h>
#include <stdatomic.h>
#include "post.h"
#include "wire.h"

static dispatch_queue_t g_line;
static MIDIClientRef g_client;
static MIDIPortRef g_port;
static MIDIEndpointRef g_source;
static bool g_on;
static NSString *g_wanted;
static MIDIPortRef g_out;
static _Atomic MIDIEndpointRef g_target;
static NSString *g_receiver;

static NSString *id_of(MIDIEndpointRef end) {
    SInt32 n = 0;
    return !end || MIDIObjectGetIntegerProperty(end, kMIDIPropertyUniqueID, &n) ? nil : [NSString stringWithFormat:@"%d", (int)n];
}

// A device as the app reads it: its id, a tab and its name.
static NSString *row_of(MIDIEndpointRef end) {
    NSString *number = id_of(end);
    CFStringRef got = NULL;
    if (!number || MIDIObjectGetStringProperty(end, kMIDIPropertyDisplayName, &got) || !got) return nil;
    NSString *name = [(__bridge_transfer NSString *)got stringByReplacingOccurrencesOfString:@"\n" withString:@" "];
    return [NSString stringWithFormat:@"%@\t%@", number, name];
}

static void post_rows(uint8_t kind, NSArray<NSString *> *rows) {
    NSData *d = [[rows componentsJoinedByString:@"\n"] dataUsingEncoding:NSUTF8StringEncoding];
    studio_post(kind, d.bytes, d.length);
}

static void send_to(MIDIEndpointRef target, const struct due *all, size_t n) {
    // Those of two words are of MIDI 2.0. The system translates for receivers of the other kind.
    bool full = false;
    for (size_t i = 0; i < n; i++) full |= all[i].words[0] >> 28 == 4;
    MIDIProtocolID protocol = full ? kMIDIProtocol_2_0 : kMIDIProtocol_1_0;
    _Alignas(MIDIEventList) uint8_t room[2048];
    MIDIEventList *list = (MIDIEventList *)room;
    MIDIEventPacket *packet = MIDIEventListInit(list, protocol);
    for (size_t i = 0; i < n; i++) {
        ByteCount words = all[i].words[0] >> 28 == 4 ? 2 : 1;
        MIDIEventPacket *next = MIDIEventListAdd(list, sizeof room, packet, all[i].time, words, all[i].words);
        if (!next) {
            MIDISendEventList(g_out, target, list);
            next = MIDIEventListAdd(list, sizeof room, MIDIEventListInit(list, protocol), all[i].time, words, all[i].words);
        }
        packet = next;
    }
    if (n) MIDISendEventList(g_out, target, list);
}

// Ends whatever sounds on a device, a little later than anything sent before is due.
static void quiet(MIDIEndpointRef target) {
    static const uint8_t ends[3] = { 123, 64, 66 };  // all notes off, and both pedals up
    struct due all[48];
    uint64_t time = AudioGetCurrentHostTime() + (uint64_t)(0.1 * AudioGetHostClockFrequency());
    for (uint32_t i = 0; i < 48; i++) all[i] = (struct due){ time, { 0x20b00000 | i / 3 << 16 | (uint32_t)ends[i % 3] << 8, 0 } };
    send_to(target, all, 48);
}

// Plays to the wanted receiver while it is there.
static void settle_out(void) {
    NSMutableArray<NSString *> *rows = [NSMutableArray array];
    MIDIEndpointRef found = 0;
    for (ItemCount i = 0; i < MIDIGetNumberOfDestinations(); i++) {
        MIDIEndpointRef end = MIDIGetDestination(i);
        NSString *row = row_of(end);
        if (!row) continue;
        [rows addObject:row];
        if ([id_of(end) isEqual:g_receiver]) found = end;
    }
    MIDIEndpointRef before = atomic_exchange(&g_target, g_out ? found : 0);
    if (before && before != found) quiet(before);
    post_rows(MSG_RECEIVERS, rows);
}

void studio_midi_send(const struct due *all, size_t n) {
    MIDIEndpointRef target = atomic_load(&g_target);
    if (target) send_to(target, all, n);
}

// Listens to the wanted device, else keeps the one it has, else takes the first; to none if that is wanted or input is off.
static void settle(void) {
    NSMutableArray<NSString *> *rows = [NSMutableArray array];
    MIDIEndpointRef first = 0, wanted = 0, same = 0;
    for (ItemCount i = 0; i < MIDIGetNumberOfSources(); i++) {
        MIDIEndpointRef source = MIDIGetSource(i);
        NSString *row = row_of(source);
        if (!row) continue;
        [rows addObject:row];
        if (!first) first = source;
        if ([id_of(source) isEqual:g_wanted]) wanted = source;
        if (source == g_source) same = source;
    }
    MIDIEndpointRef next = wanted ? wanted : same ? same : first;
    if (!g_on || [g_wanted isEqual:@"none"]) next = 0;
    if (next != g_source) {
        if (g_source) MIDIPortDisconnectSource(g_port, g_source);
        g_source = next && !MIDIPortConnectSource(g_port, next, NULL) ? next : 0;
    }
    post_rows(MSG_DEVICES, rows);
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

// Runs `then` in line, once there is a client.
static void with_client(dispatch_block_t then) {
    static dispatch_once_t once;
    dispatch_once(&once, ^{ g_line = dispatch_queue_create("studio.midi", DISPATCH_QUEUE_SERIAL); });
    dispatch_async(g_line, ^{
        if (!g_client) {
            OSStatus bad = MIDIClientCreateWithBlock(CFSTR("BloodScore"), &g_client, ^(const MIDINotification *note) {
                if (note->messageID == kMIDIMsgSetupChanged) dispatch_async(g_line, ^{ settle(); settle_out(); });
            });
            if (bad) { g_client = 0; return; }
            bad = MIDIInputPortCreateWithProtocol(g_client, CFSTR("Keys"), kMIDIProtocol_1_0, &g_port, ^(const MIDIEventList *list, void *from) {
                (void)from;
                receive(list);
            });
            if (bad || MIDIOutputPortCreate(g_client, CFSTR("Score"), &g_out)) { MIDIClientDispose(g_client); g_client = 0; g_out = 0; return; }
        }
        then();
    });
}

static NSString *text_of(const uint8_t *text, uint64_t len) { return [[NSString alloc] initWithBytes:text length:len encoding:NSUTF8StringEncoding]; }

// Turns input on or off. `device` is the unique id of the one wanted, "none", or empty for any.
void studio_midi(uint64_t on, const uint8_t *device, uint64_t len) {
    NSString *wanted = text_of(device, len);
    with_client(^{
        g_on = on != 0;
        g_wanted = wanted;
        settle();
    });
}

// Plays to the device with this unique id from now on; to none if there is no such device.
void studio_midi_out(const uint8_t *device, uint64_t len) {
    NSString *wanted = text_of(device, len);
    with_client(^{
        g_receiver = wanted;
        settle_out();
    });
}
