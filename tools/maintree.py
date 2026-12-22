"""Where the main checkout is: MAIN. A worktree has no toolchain, game files or Mednafen of its own and uses its.

Git knows it wherever the worktree lies; without git, this checkout itself.
"""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find():
    try:
        shared = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip()
    except OSError:
        shared = ''
    return os.path.normpath(os.path.dirname(shared)) if os.path.basename(shared) == '.git' else ROOT


MAIN = find()

if __name__ == '__main__':
    print(MAIN.replace(os.sep, '/'))
