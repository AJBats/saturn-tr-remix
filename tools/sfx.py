"""The level's sound effects, as the game loads them into sound RAM (the .SFX
file) and the offsets table that describes them (saturn/sound.h).

Every sample a sound plays is the PlayStation's, whole, at the
PlayStation's rate (saturn/sound.cpp gRates) and at its own level: PCM,
which a slot plays straight, or SPU ADPCM, which the sound CPU decodes as
it plays (saturn/sound.68k). A Saturn sample's is the one the PlayStation
level gives the same sound's same variant (its sound map and sound infos).
A sample the PlayStation has none for (the cutscenes have no PlayStation
level) keeps the original's: 16-bit PCM at 5512.5 Hz, or for the sounds of
SLOW_SOUNDS, at 2500 Hz, the rate they were made at (the original played
them 1.19 times as fast), and for FAST_SOUNDS, near its 11025 Hz.
Samples no sound plays take no room.

Decoding takes the sound CPU 100 to 330 cycles a sample by the block's
filter (FILTER_CYCLES): it keeps up with about three voices of the
PlayStation's own blocks, and the game drops a sound past that
(saturn/sound.cpp). So the sounds most often playing when it can't keep up
(LOAD) are stored as PCM, no work at all, while sound RAM lasts: 8-bit,
raised to full scale, its entry's attenuation bringing it back, or 16-bit,
the PlayStation's samples exactly, where 8 bits' noise is the most audible.
The others keep the PlayStation's own blocks, but for the few with no
treble (HALF): 8-bit at half the rate, no larger and no work. The Great
Pyramid's sounds leave too little room for that: there the sounds of
TIGHT_HALF are at half the rate, the power-up, the smoothest, is 16-bit, and
most of the others are coded again with filter 0 alone (encode), a third of
the work, but for a noise that a smooth sound doesn't hide (audible): those
it would be heard in keep their own blocks.

The original's aliases (ALIASES) give a sound's variant another's sample
when the level has both sounds, its own being a placeholder: only where the
PlayStation has none for it, whose own is a recording of its own. Samples
played for more than one sound are stored once.
"""
import os
import re

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SOUND_RAM_SIZE = 0x80000

ADPCM_FILTERS = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]
ADPCM_BLOCK = 16            # bytes, 28 samples

# The sound CPU's cycles a sample by the block's filter (saturn/
# soundbench.68k over blocks of one filter, Mednafen = the Saturn when no
# slot reads sound RAM), and its own a block besides (sound.68k decode and
# its voice's turn)
FILTER_CYCLES = (100, 252, 324, 328, 324)
BLOCK_CYCLES = 500
# Of the sound CPU's work whenever it had more than it could do, the share in
# 1/1000 that was each sound's: every sound in the PlayStation's own blocks,
# the bot's runs of the 15 levels (host VOICES=1), each level counting alike;
# the flood's (81) by hand, a loop that waits silent for room
LOAD = {10: 312.7, 8: 130.9, 37: 66.7, 59: 46.5, 149: 45.4, 60: 40.5, 44: 34.4, 0: 34.2, 148: 29.4, 104: 26.4,
        35: 23.8, 27: 13.8, 43: 13.0, 155: 9.1, 70: 9.0, 124: 8.6, 20: 7.9, 19: 7.9, 75: 7.9, 65: 7.7, 79: 7.3,
        87: 6.5, 154: 5.6, 92: 5.5, 116: 5.3, 85: 5.2, 86: 4.0, 143: 3.8, 31: 3.7, 4: 3.7, 147: 3.6, 73: 3.3,
        120: 3.0, 100: 2.7, 74: 2.6, 122: 2.5, 89: 2.5, 126: 2.4, 142: 2.2, 13: 2.2, 150: 2.1, 67: 1.9, 68: 1.9,
        151: 1.8, 58: 1.8, 22: 1.7, 16: 1.7, 94: 1.6, 6: 1.5, 45: 1.5, 141: 1.4, 128: 1.4, 50: 1.3, 127: 1.3,
        36: 1.2, 123: 1.2, 98: 1.1, 90: 1.1, 144: 1.1, 163: 1.1, 171: 1.1, 161: 0.9, 71: 0.9, 88: 0.9, 132: 0.8,
        80: 0.8, 101: 0.7, 29: 0.7, 3: 0.6, 34: 0.6, 64: 0.6, 66: 0.6, 84: 0.5, 28: 0.5, 81: 8}
HALF = frozenset((70, 136, 147, 148))    # nothing over 2.7 kHz to lose: the rolling rocks, the steps, the lava
TIGHT = 0.1                 # the share of a level's LOAD that finds no room, past which it is coded again
TIGHT_HALF = HALF | {104, 149}   # there: the explosion and the lava's fountains too
AUDIBLE = 5.0               # dB (audible): past it an 8-bit sample's noise is worth 16 bits
AUDIBLE_CODED = 10.0        # dB: past it a coded sample's is worth the PlayStation's own blocks
SND_POWER_UP = 155          # openlara common.h
SND_UNDERWATER = 60         # openlara common.h

# The original's lists (0MAIN 0606324a, 06063246): the sounds whose variant 0
# it plays at 2971.6 Hz (made at 2500 Hz), and at 11025 Hz.
SLOW_SOUNDS = frozenset((3, 11, 12, 13, 14, 15, 16, 18, 60, 63, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76,
                         82, 83, 85, 86, 87, 88, 89, 90, 91, 92, 93, 100, 101, 102, 104, 105, 106, 107, 129, 130,
                         132, 133, 135, 144, 145, 148, 149, 150, 154, 163, 164, 165, 166, 168))
FAST_SOUNDS = frozenset((58,))

# The original's aliases (0MAIN 060631d8): sound, variant -> the sound,
# variant whose sample it plays.
ALIASES = ((14, 0, 14, 1), (117, 0, 153, 0), (170, 0, 70, 0), (99, 0, 70, 0), (136, 0, 70, 0),
           (172, 0, 82, 0), (64, 0, 63, 0))

LENGTH_MAX = 0x10000        # samples a slot plays straight (SCSP loop end is 16 bits)


def sound_defines():
    """SOUND_* constants of saturn/sound.h."""
    src = open(os.path.join(ROOT, "saturn", "sound.h")).read()
    return {k: int(v, 0) for k, v in re.findall(r"#define (SOUND_\w+)\s+(0x[0-9A-Fa-f]+|\d+)", src)}


def adpcm_decode(data):
    """PlayStation SPU ADPCM to 16-bit samples."""
    out = []
    old = older = 0
    for b in range(0, len(data) - 15, 16):
        hdr = data[b]
        shift = hdr & 15
        f = (hdr >> 4) & 7
        f0, f1 = ADPCM_FILTERS[f] if f < 5 else (0, 0)
        if shift > 12:
            shift = 9
        for i in range(28):
            byte = data[b + 2 + i // 2]
            n = (byte >> 4) if i & 1 else (byte & 15)
            if n >= 8:
                n -= 16
            s = (n << 12) >> shift
            s += (old * f0 + older * f1 + 32) >> 6
            s = max(-32768, min(32767, s))
            older, old = old, s
            out.append(s)
    return np.array(out, float)


def sample_ids(sound_map, sound_infos):
    """{sample index: [(sound ID, variant)]}"""
    ids = {}
    for sid, m in enumerate(sound_map):
        if 0 <= m < len(sound_infos):
            first, _, _, flags = sound_infos[m]
            for k in range((flags >> 2) & 15):
                ids.setdefault(first + k, []).append((sid, k))
    return ids


def decode_cycles(data):
    """The sound CPU's mean cycles a sample decoding ADPCM data."""
    blocks = len(data) // ADPCM_BLOCK
    total = sum(FILTER_CYCLES[f if f < 5 else 0] * 28 + BLOCK_CYCLES
                for f in ((data[b * ADPCM_BLOCK] >> 4) & 7 for b in range(blocks)))
    return total // max(1, 28 * blocks)


def encode(data):
    """ADPCM data coded again with filter 0 alone, the cheapest to decode: each
    block at the shift with the least error, its flags kept."""
    x = adpcm_decode(data).reshape(-1, 28)
    least = np.full(len(x), np.inf)
    shifts = np.zeros(len(x), int)
    nibbles = np.zeros(x.shape, int)
    for shift in range(13):
        step = 1 << (12 - shift)
        n = np.clip(np.rint(x / step), -8, 7).astype(int)
        error = ((n * step - x) ** 2).sum(1)
        better = error < least
        least[better], shifts[better], nibbles[better] = error[better], shift, n[better]
    nibbles &= 15
    out = np.zeros((len(x), ADPCM_BLOCK), np.uint8)
    out[:, 0] = shifts
    out[:, 1] = np.frombuffer(data, np.uint8).reshape(-1, ADPCM_BLOCK)[:, 1]
    out[:, 2:] = nibbles[:, 0::2] | nibbles[:, 1::2] << 4
    return out.tobytes()


def audible(x, y):
    """How far y's noise stands out of the sound x, in dB: in each 46 ms the
    noise over the sound in the band where it is the most, the sound's loud
    parts counting the most. A smooth sound (a bubble) hides no hiss, a
    crash hides it all."""
    n = 512
    def bands(z):
        z = z[:max(1, len(z) // n) * n]
        z = np.pad(z, (0, -len(z) % n)).reshape(-1, n)
        power = np.abs(np.fft.rfft(z * np.hanning(n), axis=1)) ** 2
        return np.add.reduceat(power, np.linspace(0, n // 2 + 1, 21).astype(int)[:-1], axis=1) + 1
    sound, noise = bands(x), bands(y - x)
    loud = sound.sum(1)
    return float((10 * np.log10(noise / sound).max(1) * loud).sum() / loud.sum())


def pcm8(data, atten_max):
    """(ADPCM data decoded to 8-bit PCM raised to full scale, the SCSP level
    steps of 0.375 dB that bring it back)"""
    return raise8(adpcm_decode(data), atten_max)


def raise8(x, atten_max):
    """The samples in 8 bits raised to full scale, and pcm8's level steps."""
    peak = max(1.0, np.abs(x).max())
    atten = int(np.clip(np.floor(20 * np.log10(32512 / peak) / 0.375), 0, atten_max))
    y = np.rint(x * 10 ** (atten * 0.375 / 20) / 256)
    return np.clip(y, -128, 127).astype(np.int8).tobytes(), atten


def pcm8_decode(data, atten):
    """pcm8's data as it sounds, in 16-bit samples."""
    return np.frombuffer(data, np.int8) * 256.0 * 10 ** (-atten * 0.375 / 20)


def pcm8_half(data, atten_max):
    """pcm8 of the data at half its rate, raised where the SCSP, drawing
    straight lines between samples, softens it more than at the whole rate."""
    x = adpcm_decode(data)
    n = len(x) // 2
    turns = np.arange(n // 2 + 1) / len(x)      # of a cycle a sample
    raised = (np.sinc(turns) / np.sinc(2 * turns)) ** 2
    return raise8(np.fft.irfft(np.fft.rfft(x)[:n // 2 + 1] * raised, n) / 2, atten_max)


def pcm16(data):
    """ADPCM data decoded to 16-bit PCM (big-endian), as the sound CPU would."""
    return adpcm_decode(data).astype(">i2").tobytes()


class Sfx:
    """The .SFX file of a level and its offsets table."""

    def __init__(self, lvl, ps1):
        self.defs = sound_defines()
        self.budget = SOUND_RAM_SIZE - self.defs["SOUND_SAMPLES_ADDR"]
        self.saturn = [lvl.samples[i] for i in range(len(lvl.samples))]
        self.ids = sample_ids(lvl.sound_map, lvl.sound_infos)
        self.aliases = self.find_aliases(lvl)
        self.ps1 = ps1.samples if ps1 is not None and ps1.samples else []
        # Saturn sample: the PlayStation's for the same sound and variant
        self.ps1_of = {}
        if self.ps1:
            by_id = {u: j for j, uses in sample_ids(ps1.sound_map, ps1.sound_infos).items() for u in uses}
            for i, uses in self.ids.items():
                for u in uses:
                    j = by_id.get(u)
                    if j is not None and j < len(self.ps1) and len(self.ps1[j]) >= ADPCM_BLOCK:
                        self.ps1_of[i] = j
                        break
        self.aliases = {i: j for i, j in self.aliases.items() if i not in self.ps1_of}

    def rate_of(self, i):
        """The rate the original's sample i plays at here (SOUND_RATE_*)."""
        firsts = {sid for sid, k in self.ids.get(i, []) if k == 0}
        if firsts & FAST_SOUNDS:
            return self.defs["SOUND_RATE_FAST"]
        if firsts & SLOW_SOUNDS:
            return self.defs["SOUND_RATE_SLOW"]
        return self.defs["SOUND_RATE_NORMAL"]

    def find_aliases(self, lvl):
        """{sample: the sample it plays}, for the aliases whose sounds are both
        in the level (as the original's loader takes them)."""
        def sample(sid, k):
            m = lvl.sound_map[sid] if sid < len(lvl.sound_map) else -1
            if not 0 <= m < len(lvl.sound_infos):
                return None
            i = lvl.sound_infos[m][0] + k
            return i if i < len(self.saturn) else None
        out = {}
        for sid, k, tid, tk in ALIASES:
            s, t = sample(sid, k), sample(tid, tk)
            if s is not None and t is not None:
                out[s] = t
        return out

    def adpcm(self, j):
        data = bytes(self.ps1[j])
        return data[:len(data) // ADPCM_BLOCK * ADPCM_BLOCK]

    def source(self, i, forms):
        """Sample i's data, its key (which data it is), its entry's flags and
        its decoding's cycles a sample (0: none)."""
        d = self.defs
        k = self.aliases.get(i, i)
        if k in self.ps1_of:
            j = self.ps1_of[k]
            form = forms.get(j)
            if form == 16:
                return pcm16(self.adpcm(j)), ("decoded", j), (d["SOUND_FORMAT_PCM16"] << d["SOUND_FORMAT_SHIFT"] |
                                                            d["SOUND_RATE_FAST"] << d["SOUND_RATE_SHIFT"]), 0
            if form in (8, "half"):
                data, atten = (pcm8 if form == 8 else pcm8_half)(self.adpcm(j), d["SOUND_ATTEN_MASK"])
                return data, ("decoded", j), (d["SOUND_FORMAT_PCM8"] << d["SOUND_FORMAT_SHIFT"] |
                                              atten << d["SOUND_ATTEN_SHIFT"] |
                                              d["SOUND_RATE_FAST" if form == 8 else "SOUND_RATE_HALF"]
                                              << d["SOUND_RATE_SHIFT"]), 0
            data = encode(self.adpcm(j)) if form == "coded" else self.adpcm(j)
            return data, ("ps1", j), (d["SOUND_FORMAT_ADPCM"] << d["SOUND_FORMAT_SHIFT"] |
                                      d["SOUND_RATE_FAST"] << d["SOUND_RATE_SHIFT"]), decode_cycles(data)
        data = bytes(self.saturn[k])[:2 * LENGTH_MAX]
        return data, ("saturn", k), (d["SOUND_FORMAT_PCM16"] << d["SOUND_FORMAT_SHIFT"] |
                                     self.rate_of(k) << d["SOUND_RATE_SHIFT"]), 0

    def layout(self, forms):
        """(file data, offsets table), each PlayStation sample in its form: 8
        or 16 (PCM of so many bits), "half" (8-bit PCM at half the rate),
        "coded" (encode) or, not in forms, its own blocks."""
        data, entries, placed = bytearray(), [], {}
        self.counts = {"ps1": 0, "decoded": 0, "saturn": 0, "none": 0}
        for i in range(len(self.saturn)):
            if i not in self.ids:
                entries += [0, 0]
                self.counts["none"] += 1
                continue
            sample, key, flags, cycles = self.source(i, forms)
            self.counts[key[0]] += 1
            if key not in placed:
                placed[key] = len(data)
                data += sample
                while len(data) & 3:
                    data.append(0)
            entries += [placed[key] | flags, len(sample) | (cycles >> 1) << self.defs["SOUND_COST_SHIFT"]]
        return data, entries

    def build(self):
        """(file data, offsets table: two words a sample)"""
        played = sorted({self.ps1_of[self.aliases.get(i, i)] for i in self.ids
                         if self.aliases.get(i, i) in self.ps1_of})
        sounds = {}
        for k, uses in self.ids.items():
            if k in self.ps1_of:
                sounds.setdefault(self.ps1_of[k], set()).update(sid for sid, _ in uses)
        x = {j: adpcm_decode(self.adpcm(j)) for j in played}
        hiss8 = {j: audible(x[j], pcm8_decode(*pcm8(self.adpcm(j), self.defs["SOUND_ATTEN_MASK"]))) for j in played}
        # the underwater sound, long and with little over it, keeps its blocks
        load = {j: sum(LOAD.get(sid, 0) for sid in sounds[j]) if len(x[j]) <= LENGTH_MAX else 0
                for j in played if sounds[j] != {SND_UNDERWATER}}

        def extra(j, form):
            """The bytes sample j takes more in the form than in the one it has."""
            def stored(form):
                bits = {8: 8, 16: 16, "half": 4}.get(form)
                return (len(x[j]) * bits // 8 if bits else len(self.adpcm(j))) + 3 & ~3
            return stored(form) - stored(forms.get(j, 0))

        def place(j, form):
            """Sample j in the form, if it fits."""
            nonlocal room
            fits = extra(j, form) <= room
            if fits:
                room -= extra(j, form)
                forms[j] = form
            return fits

        # the most work for its room first
        def by_load(form):
            return sorted((j for j in load if load[j]), key=lambda j: (-load[j] / extra(j, form(j)), j))
        all_room = self.budget - len(self.layout({})[0])
        forms, room = {}, all_room
        wide = lambda j: 16 if hiss8[j] > AUDIBLE else 8
        left = sum(load[j] for j in by_load(wide) if not place(j, wide(j)))
        if left > TIGHT * sum(load.values()):
            forms, room = {}, all_room
            hiss = {j: audible(x[j], adpcm_decode(encode(self.adpcm(j)))) for j in load}
            for j in load:
                if sounds[j] <= TIGHT_HALF:
                    place(j, "half")
            for j in sorted(by_load(wide), key=lambda j: sounds[j] != {SND_POWER_UP}):
                if j not in forms and not place(j, wide(j) if sounds[j] == {SND_POWER_UP} else 8) and hiss[j] <= AUDIBLE_CODED:
                    forms[j] = "coded"
        # no longer than its own blocks and no work, for the sounds that can take it
        for j in load:
            if j not in forms and sounds[j] <= HALF:
                place(j, "half")
        for j in sorted(forms, key=lambda j: (-hiss8[j], j)):
            if forms[j] == 8:
                place(j, 16)
        self.forms = forms
        data, entries = self.layout(forms)
        if len(data) > self.budget:
            raise ValueError(f"{len(data)} bytes of sound samples, {self.budget} fit")
        assert len(data) <= self.defs["SOUND_OFFSET_MASK"]
        return bytes(data), entries
