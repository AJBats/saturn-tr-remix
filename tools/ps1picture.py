"""One of the PlayStation's full-screen pictures (DELDATA/*.RAW on its disc) as the game shows them
(BINDATA/*.BIN, saturn/screen.h): "THE END", which the Saturn's disc hasn't.

    ps1picture.py END.RAW THEEND.BIN

A .RAW is packed with Rob Northen's method 2 ("RNC\\2"): 384x256 pixels, 15-bit, little-endian. Core's own
Saturn copies of these pictures (CRED224.BIN of CRED.RAW) are the whole 384x256 brought down to 352x224, so
this one is too: 15-bit, big-endian, the top bit set in all but black, which is 0.
"""
import struct
import sys

import numpy as np
from PIL import Image

FROM = (384, 256)
TO = (352, 224)


def unpack(data):
    """An RNC method 2 file's bytes unpacked."""
    if data[:4] != b"RNC\2":
        raise ValueError("not an RNC method 2 file")
    size = struct.unpack_from(">I", data, 4)[0]
    at, bits, left = 18, 0, 0
    out = bytearray()

    def byte():
        nonlocal at
        at += 1
        return data[at - 1]

    def bit():
        nonlocal bits, left
        if not left:
            bits, left = byte(), 8
        left -= 1
        return bits >> left & 1

    def distance():
        high = 0
        if bit():
            high = bit()
            if bit():
                high = high * 2 + bit() | 4
                if not bit():
                    high = high * 2 + bit()
            elif not high:
                high = bit() + 2
        return (high << 8 | byte()) + 1

    def again(back, count):
        for _ in range(count):
            out.append(out[-back])

    bit(), bit()    # the file's lock and key flags
    while len(out) < size:
        if not bit():                       # 0: a byte as it is
            out.append(byte())
        elif not bit():                     # 10: 4 to 8 bytes again, or a run as it is
            count = bit() + 4
            if bit():
                count = (count - 1) * 2 + bit()
            if count == 9:
                run = 0
                for _ in range(4):
                    run = run * 2 + bit()
                for _ in range((run + 3) * 4):
                    out.append(byte())
            else:
                again(distance(), count)
        elif not bit():                     # 110: 2 bytes again, near
            again(byte() + 1, 2)
        elif not bit():                     # 1110: 3 bytes again
            again(distance(), 3)
        else:                               # 1111: 9 or more bytes again, or a block's end
            count = byte() + 8
            if count == 8:
                if not bit():
                    break
            else:
                again(distance(), count)
    if len(out) != size:
        raise ValueError(f"unpacked to {len(out)} bytes, not {size}")
    return bytes(out)


def saturn_picture(raw):
    """A .RAW file's bytes as a BINDATA picture's."""
    pixels = np.frombuffer(unpack(raw), "<u2").reshape(FROM[1], FROM[0])
    out = np.zeros((TO[1], TO[0]), np.uint16)
    for shift in (0, 5, 10):
        channel = Image.fromarray((pixels >> shift & 31).astype(np.float32))
        small = np.asarray(channel.resize(TO, Image.BOX))
        out |= (np.clip(np.floor(small + 0.5), 0, 31).astype(np.uint16) << shift)
    out[out != 0] |= 0x8000
    return out.astype(">u2").tobytes()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], "rb") as f:
        picture = saturn_picture(f.read())
    with open(sys.argv[2], "wb") as f:
        f.write(picture)
