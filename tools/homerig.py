"""What the tools need to know of this home's machines and must not be published: read from one file in the user's own
folder, outside every checkout, so that it can't be committed and all projects and worktrees share it.

    ~/.saturn-rig.json      (C:\\Users\\NAME\\.saturn-rig.json; SATURN_RIG names another file)
    {"plug_id": "...", "prime_share": "\\\\\\\\ADDRESS\\\\SHARE"}

plug_id is what the Saturn's smart plug calls itself (the Shelly app's device id; http://PLUG/rpc/Shelly.GetDeviceInfo).
prime_share is the testing PC's shared folder; in JSON each backslash is written twice. A project may add names of its own;
a name it doesn't know is left alone.
"""
import json
import os
import sys

FILE = os.environ.get('SATURN_RIG') or os.path.join(os.path.expanduser('~'), '.saturn-rig.json')
MEANS = {'plug_id': "the id of the Saturn's smart plug", 'prime_share': "the testing PC's shared folder"}


def setting(name):
    """The file's value for name; ends the program, saying what to write where, if there is none."""
    what = f'"{name}" ({MEANS.get(name, "a setting")})'
    try:
        with open(FILE, encoding='utf-8-sig') as f:
            value = json.load(f).get(name)
    except FileNotFoundError:
        sys.exit(f'{FILE} is missing: it has to give {what}. tools/homerig.py shows how it is written.')
    except (OSError, ValueError, AttributeError) as e:
        sys.exit(f"{FILE} can't be read ({e}): it has to give {what}. tools/homerig.py shows how it is written.")
    if not value or not isinstance(value, str):
        sys.exit(f'{FILE} has no {what}. tools/homerig.py shows how it is written.')
    return value
