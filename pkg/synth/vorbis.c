// The same public-domain stb_vorbis v1.22 as MuseScore 4.7.8, vendored
// unchanged from src/framework/audio/thirdparty/stb. Keep its opaque handle
// and all borrows within this call. Output is owned by Blood, not malloc.
#include <limits.h>
#include <stddef.h>
#define STB_VORBIS_NO_STDIO
#define STB_VORBIS_NO_PUSHDATA_API
#define STB_VORBIS_MAX_CHANNELS 1
#include "vendor/stb_vorbis.c"

int ms_synth_vorbis(const unsigned char *data, size_t bytes, short *dst, size_t count)
{
    if (bytes > INT_MAX || count > INT_MAX) return 0;
    stb_vorbis *v = stb_vorbis_open_memory(data, (int)bytes, NULL, NULL);
    if (!v) return 0;
    int n = 0;
    if (stb_vorbis_get_info(v).channels == 1)
        n = stb_vorbis_get_samples_short_interleaved(v, 1, dst, (int)count);
    stb_vorbis_close(v);
    return n;
}
