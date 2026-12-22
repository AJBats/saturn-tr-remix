"""The PlayStation's videos as the main checkout packed them, for a worktree with the same video tools.

    sharefmv.py MAIN_BUILD_FMV OUTDIR TOOL [TOOL ...]    exit 0 if OUTDIR has them now, 1 if they are to be packed here
    sharefmv.py --own OUTDIR                             before packing there: the packer gets a file of its own

FMV.TRK, 212 MB, becomes a hard link to the main checkout's; INDEX.BIN is a copy. Only where each TOOL (what make packs
them again for) is the main checkout's own, line ends aside, and none there is newer than its FMV.TRK. The link's date
is brought past this worktree's tools, so make finds it up to date.

The packer writes over FMV.TRK in place, through every link to it. So --own puts an empty file in a linked one's place:
what the other checkouts have stays as it is. Its date is 1970, so that make packs again if the packing stops halfway,
and no worktree links to it meanwhile.
"""
import os
import shutil
import sys


def text(path):
    with open(path, 'rb') as f:
        return f.read().replace(b'\r\n', b'\n')


def share(theirs, out, tools):
    if os.path.normcase(os.path.abspath(theirs)) == os.path.normcase(os.path.abspath(out)):
        return False
    main_tree = os.path.dirname(os.path.dirname(os.path.abspath(theirs)))
    track = os.path.join(theirs, 'FMV.TRK')
    try:
        for tool in tools:
            twin = os.path.join(main_tree, tool)
            if text(tool) != text(twin) or os.path.getmtime(twin) > os.path.getmtime(track):
                return False
        os.makedirs(out, exist_ok=True)
        shutil.copyfile(os.path.join(theirs, 'INDEX.BIN'), os.path.join(out, 'INDEX.BIN'))
        temp = os.path.join(out, 'FMV.TRK.tmp')
        os.link(track, temp)
        os.replace(temp, os.path.join(out, 'FMV.TRK'))
    except OSError:
        return False
    newest = max(os.path.getmtime(t) for t in tools)
    if os.path.getmtime(track) <= newest:
        os.utime(track, (newest + 1, newest + 1))
    os.utime(os.path.join(out, 'INDEX.BIN'))
    return True


def own(out):
    mine = os.path.join(out, 'FMV.TRK')
    if os.path.exists(mine) and os.stat(mine).st_nlink > 1:
        temp = mine + '.tmp'
        open(temp, 'wb').close()
        os.utime(temp, (0, 0))
        os.replace(temp, mine)


def main():
    if sys.argv[1] == '--own':
        own(sys.argv[2])
        return 0
    theirs, out, tools = sys.argv[1], sys.argv[2], sys.argv[3:]
    if share(theirs, out, tools):
        print(f"{out}: the main checkout's videos, linked")
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main())
