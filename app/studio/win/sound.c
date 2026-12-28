// SPDX-License-Identifier: MIT
// The feeder owns WASAPI and COM. The window only reads the playback cursor.
#include "native.h"
#include <initguid.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <mmreg.h>

// The SDK declares these WASAPI IDs but uuid.lib omits their definitions.
DEFINE_GUID(CLSID_MMDeviceEnumerator, 0xbcde0395, 0xe52f, 0x467c, 0x8e, 0x3d, 0xc4, 0x57, 0x92, 0x91, 0x69, 0x2e);
DEFINE_GUID(IID_IMMDeviceEnumerator, 0xa95664d2, 0x9614, 0x4f35, 0xa7, 0x46, 0xde, 0x8d, 0xb6, 0x36, 0x17, 0xe6);
DEFINE_GUID(IID_IAudioClient, 0x1cb9ad4c, 0xdbfa, 0x4c32, 0xb1, 0x78, 0xc2, 0xf5, 0x68, 0xa7, 0x03, 0xb2);
DEFINE_GUID(IID_IAudioRenderClient, 0xf294acfc, 0x3146, 0x4483, 0xa7, 0xbf, 0xad, 0xdc, 0xa7, 0xc2, 0x60, 0xe2);

static IAudioClient *client;
static IAudioRenderClient *render;
static UINT32 capacity;
static int running, initialized;
static SRWLOCK cursor = SRWLOCK_INIT;
static uint64_t turn, played, written;
static struct due notes[4096];
static size_t count;

void studio_sound_close(void) {
    if (client) IAudioClient_Stop(client);
    if (render) IAudioRenderClient_Release(render);
    if (client) IAudioClient_Release(client);
    client = NULL;
    render = NULL;
    if (initialized) CoUninitialize();
    initialized = 0;
}

uint32_t studio_sound_open(void) {
    IMMDeviceEnumerator *devices = NULL;
    IMMDevice *device = NULL;
    WAVEFORMATEX fmt = { WAVE_FORMAT_IEEE_FLOAT, 2, 48000, 48000 * 8, 8, 32, 0 };
    HRESULT hr = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    initialized = SUCCEEDED(hr);
    if (!initialized && hr != RPC_E_CHANGED_MODE) return 0;
    hr = CoCreateInstance(&CLSID_MMDeviceEnumerator, NULL, CLSCTX_ALL, &IID_IMMDeviceEnumerator, (void **)&devices);
    if (SUCCEEDED(hr)) hr = IMMDeviceEnumerator_GetDefaultAudioEndpoint(devices, eRender, eMultimedia, &device);
    if (SUCCEEDED(hr)) hr = IMMDevice_Activate(device, &IID_IAudioClient, CLSCTX_ALL, NULL, (void **)&client);
    if (device) IMMDevice_Release(device);
    if (devices) IMMDeviceEnumerator_Release(devices);
    if (SUCCEEDED(hr)) hr = IAudioClient_Initialize(client, AUDCLNT_SHAREMODE_SHARED,
        AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY, 300000, 0, &fmt, NULL);
    if (SUCCEEDED(hr)) hr = IAudioClient_GetBufferSize(client, &capacity);
    if (SUCCEEDED(hr)) hr = IAudioClient_GetService(client, &IID_IAudioRenderClient, (void **)&render);
    if (FAILED(hr)) { studio_sound_close(); return 0; }
    return fmt.nSamplesPerSec;
}

void studio_sound_cut(uint64_t next, uint64_t play) {
    running = 0;
    written = count = 0;
    IAudioClient_Stop(client);
    IAudioClient_Reset(client);
    AcquireSRWLockExclusive(&cursor);
    turn = next;
    played = 0;
    ReleaseSRWLockExclusive(&cursor);
    if (play) running = SUCCEEDED(IAudioClient_Start(client));
}

uint64_t studio_sound_played(uint64_t which) {
    AcquireSRWLockShared(&cursor);
    uint64_t n = which == turn ? played : 0;
    ReleaseSRWLockShared(&cursor);
    return n;
}

uint32_t studio_sound_tell(const uint32_t *rows, uint64_t len) {
    if (len % 3 || len / 3 > ARRAYSIZE(notes) - count) return 0;
    for (uint64_t i = 0; i < len; i += 3)
        notes[count++] = (struct due){ written + rows[i], { rows[i + 1], rows[i + 2] } };
    if (!running) { studio_midi_send(notes, count); count = 0; }
    return 1;
}

uint32_t studio_sound_write(const float *stereo, uint64_t len, uint64_t most) {
    if (!running || len % 2 || len / 2 > capacity || len / 2 > most) return 0;
    UINT32 n = (UINT32)(len / 2);
    ULONGLONG until = GetTickCount64() + 2000;
    for (;;) {
        UINT32 pad;
        if (FAILED(IAudioClient_GetCurrentPadding(client, &pad)) || pad > written) return 0;
        uint64_t heard = written - pad;
        AcquireSRWLockExclusive(&cursor);
        played = heard;
        ReleaseSRWLockExclusive(&cursor);
        size_t i = 0;
        while (i < count && notes[i].time <= heard) ++i;
        if (i) {
            studio_midi_send(notes, i);
            count -= i;
            memmove(notes, notes + i, count * sizeof(*notes));
        }
        if (pad + n <= most && pad + n <= capacity) break;
        if (GetTickCount64() >= until) return 0;
        Sleep(1);
    }
    BYTE *out;
    if (FAILED(IAudioRenderClient_GetBuffer(render, n, &out))) return 0;
    memcpy(out, stereo, n * 8);
    if (FAILED(IAudioRenderClient_ReleaseBuffer(render, n, 0))) return 0;
    written += n;
    return 1;
}
