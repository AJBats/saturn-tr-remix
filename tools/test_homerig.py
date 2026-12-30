"""Tests tools/homerig.py and what reads it, on made-up settings files, nothing on the network: python -I tools/test_homerig.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = tempfile.mkdtemp(prefix='test_homerig_')
FILE = os.path.join(FOLDER, 'rig.json')
failures = 0


def run(code, *args, share=None):
    env = {k: v for k, v in os.environ.items() if k != 'PRIME_SHARE'}
    env.update(SATURN_RIG=FILE, LOCALAPPDATA=FOLDER, **({'PRIME_SHARE': share} if share else {}))
    how = ['-c', f'import sys; sys.path.insert(0, {HERE!r}); ' + code] if code else [os.path.join(HERE, 'onprime.py'), *args]
    r = subprocess.run([sys.executable, '-I', *how], env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def check(what, ok, seen):
    global failures
    print(('ok    ' if ok else 'FAIL  ') + what + ('' if ok else f': {seen}'))
    failures += not ok


def write(text):
    with open(FILE, 'w', encoding='utf-8') as f:
        f.write(text)


JOB = ('--why', 'a test', '--', 'tools/homerig.py')
FIND = "import hw; hw.plug_get = lambda host, *a, **k: {'id': 'a-plug'}; hw.socket.getaddrinfo = " \
       "lambda name, *a: [(0, 0, 0, '', (name, 80))]; print(hw.plug_address(False))"
code, text = run('import hw; print("fine")')
check('no file: hw.py still loads, for what needs no plug', code == 0 and 'fine' in text, text)
code, text = run('import hw; hw.status()')
check('no file: the plug says what is missing, and where', code == 1 and FILE in text and '"plug_id"' in text and 'Trace' not in text, text)
code, text = run('', *JOB)
check('no file: so does onprime.py', code == 1 and FILE in text and '"prime_share"' in text and 'Trace' not in text, text)
code, text = run('', '--dry', *JOB)
check('no file: --dry sends nothing and needs none', code == 0, text)
write('{"plug_id": "a-plug"')
code, text = run('import hw; hw.status()')
check('a broken file is said to be broken', code == 1 and "can't be read" in text and 'Trace' not in text, text)
write(json.dumps({'plug_id': 'a-plug', 'another': 1}))
code, text = run(FIND)
check('the plug is looked for by the name the file gives', code == 0 and 'a-plug.local' in text, text)
code, text = run('', *JOB)
check('a name that is not in the file is named', code == 1 and 'has no "prime_share"' in text, text)
write(json.dumps({'prime_share': os.path.join(FOLDER, 'from_file')}))
code, text = run('', *JOB)
check("onprime.py opens the file's share", code == 1 and 'from_file' in text and 'does not open' in text, text)
code, text = run('', *JOB, share=os.path.join(FOLDER, 'from_env'))
check('PRIME_SHARE goes before the file', code == 1 and 'from_env' in text, text)
print('all passed' if not failures else f'{failures} failed')
sys.exit(bool(failures))
