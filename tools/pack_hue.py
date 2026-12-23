"""pack_level.py with the level's room textures on hue rows (tools/huerows.py, the two ladders): a
trial, apart from pack_level.py so that the levels packed without it are the game's own.

    HUE_CURVE=ps1 python -I tools/pack_hue.py DATA LEVEL OUT.PKD PSXDATA      (as pack_level.py)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import huerows  # noqa: E402
import pack_level  # noqa: E402

Table = pack_level.TextureTable
drop_unread, pack = Table.drop_unread, Table.pack


def drop_unread_on_rows(self):
    self.hue = huerows.apply(self.lvl, self, pack_level.ROOM_TABLES, pack_level.TABLE_BYTES)
    drop_unread(self)


def pack_on_rows(self):
    """A room texture's mean colour, a face without its texture, as its palette number."""
    out = bytearray(pack(self))
    for i in range(len(self.lvl.room_textures)):
        mean, = struct.unpack_from(">H", out, i * 16 + 8)
        struct.pack_into(">H", out, i * 16 + 8, self.hue.word(mean))
    return bytes(out)


Table.drop_unread, Table.pack = drop_unread_on_rows, pack_on_rows
pack_level.main()
