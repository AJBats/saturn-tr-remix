// The saved game's packing (saturn/os.cpp; the host's save test, host/savetest.h).

#ifndef SAVEPACK_H
#define SAVEPACK_H

// The file is packed: runs of 8 tokens after a byte of flags, a set bit a
// byte as it is, a clear one a copy of 3 to 258 bytes from 1 to 256 back.
// A plain file, as games saved before were, starts with a zero byte.
static uint8* savePack(const uint8* src, const uint8* end, uint8* dst)
{
    const uint8* start = src;
    uint8* flags = dst;
    uint32 bit = 0;

    while (src < end)
    {
        bit >>= 1;
        if (!bit)
        {
            bit = 128;
            flags = dst++;
            *flags = 0;
        }

        int32 most = X_MIN(end - src, 258);
        int32 best = 2;
        const uint8* from = src;
        const uint8* stop = X_MAX(start, src - 256);
        for (const uint8* p = src - 1; p >= stop; p--)
        {
            if (p[0] != src[0] || p[best] != src[best])
                continue;
            int32 n = 1;
            while (n < most && p[n] == src[n]) {
                n++;
            }
            if (n > best)
            {
                best = n;
                from = p;
                if (n == most)
                    break;
            }
        }

        if (from == src)
        {
            *flags |= bit;
            *dst++ = *src++;
        }
        else
        {
            *dst++ = src - from - 1;
            *dst++ = best - 3;
            src += best;
        }
    }
    return dst;
}

// The file's zeros past its packed bytes unpack too, to bytes past the game's:
// dst has room for them.
static void saveUnpack(const uint8* src, const uint8* end, uint8* dst)
{
    while (src < end)
    {
        uint32 flags = *src++;
        for (uint32 bit = 128; bit && src < end; bit >>= 1)
        {
            if (flags & bit) {
                *dst++ = *src++;
                continue;
            }
            const uint8* from = dst - *src++ - 1;
            for (int32 n = *src++ + 3; n; n--) {
                *dst++ = *from++;
            }
        }
    }
}

#endif
