"""The PlayStation's videos as the main checkout packed them, for a worktree with the same video tools.

    sharefmv.py link MAIN_BUILD_FMV OUTDIR TOOL [TOOL ...]    exit 0 if OUTDIR has the videos these tools make, 1 if they
                                                              are to be packed here
    sharefmv.py own OUTDIR                                    before packing there: the packer gets a file of its own
    sharefmv.py done OUTDIR TOOL [TOOL ...]                   after it

OUTDIR/made holds the fingerprint of the TOOLs (what make packs the videos again for; line ends aside) that FMV.TRK was
packed with; make goes by its date. FMV.TRK, 212 MB, becomes a hard link to the main checkout's, INDEX.BIN a copy, if
that one was packed with the same tools. A linked file's date says nothing, as its names share one. An FMV.TRK from
before there were such files counts as its checkout's tools' if it is newer than they are.

The packer writes over FMV.TRK in place, through every link to it. So `own` puts an empty file in a linked one's place:
what the other checkouts have stays as it is.
"""
import hashlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import links  # noqa: E402


def fingerprint(tools, tree='.'):
    h = hashlib.sha1()
    for tool in tools:
        with open(os.path.join(tree, tool), 'rb') as f:
            h.update(hashlib.sha1(f.read().replace(b'\r\n', b'\n')).digest())
    return h.hexdigest()


def packed_with(folder, tools):
    """The fingerprint of the tools a folder's videos were packed with, None if that can't be told."""
    track, tree = os.path.join(folder, 'FMV.TRK'), os.path.dirname(os.path.dirname(os.path.abspath(folder)))
    try:
        if not os.path.getsize(track) or not os.path.getsize(os.path.join(folder, 'INDEX.BIN')):
            return None
        if os.path.exists(os.path.join(folder, 'made')):
            with open(os.path.join(folder, 'made')) as f:
                return f.read().strip()
        if os.stat(track).st_nlink == 1 or os.path.exists(os.path.join(folder, 'cache')):
            if all(os.path.getmtime(os.path.join(tree, t)) <= os.path.getmtime(track) for t in tools):
                return fingerprint(tools, tree)
    except OSError:
        pass
    return None


def done(out, tools):
    with open(os.path.join(out, 'made'), 'w') as f:
        f.write(fingerprint(tools) + '\n')


def link(theirs, out, tools):
    want = fingerprint(tools)
    if packed_with(out, tools) != want:
        if packed_with(theirs, tools) != want:
            return 1
        temp = os.path.join(out, 'FMV.TRK.tmp')
        try:
            os.makedirs(out, exist_ok=True)
            shutil.copyfile(os.path.join(theirs, 'INDEX.BIN'), os.path.join(out, 'INDEX.BIN'))
            os.link(os.path.join(theirs, 'FMV.TRK'), temp)
            links.lock(temp)
            links.put(temp, os.path.join(out, 'FMV.TRK'))
        except OSError:
            return 1
        print(f"{out}: the main checkout's videos, linked")
    done(out, tools)
    return 0


def own(out):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'made'), 'w') as f:
        f.write('packing\n')
    os.utime(os.path.join(out, 'made'), (0, 0))         # still to be made if the packing stops halfway
    track = os.path.join(out, 'FMV.TRK')
    if os.path.exists(track) and (os.stat(track).st_nlink > 1 or links.locked(track)):
        open(track + '.tmp', 'wb').close()
        links.put(track + '.tmp', track)


if __name__ == '__main__':
    if sys.argv[1] == 'link':
        sys.exit(link(sys.argv[2], sys.argv[3], sys.argv[4:]))
    elif sys.argv[1] == 'own':
        own(sys.argv[2])
    else:
        done(sys.argv[2], sys.argv[3:])
