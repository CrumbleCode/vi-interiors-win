"""Upstream's small C programs, compiled with Visual Studio's compiler: its compiled.py wants gcc."""
import os
import subprocess
from pathlib import Path

import compiled

MADE = Path(__file__).resolve().parent.parent / 'work' / 'tools'


def program(name):
    source, made = Path(compiled.TOOLS) / (name + '.c'), MADE / (name + '.exe')
    if not made.exists() or made.stat().st_mtime < source.stat().st_mtime:
        MADE.mkdir(parents=True, exist_ok=True)
        where = Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Microsoft Visual Studio/Installer/vswhere.exe'
        studio = subprocess.run([str(where), '-latest', '-products', '*', '-property', 'installationPath'], capture_output=True, text=True, check=True).stdout.strip()
        script = MADE / 'compile.cmd'
        script.write_text('@set "PATH=%%PATH%%;%s"\n@call "%s\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n@cl /nologo /O2 /std:c17 /D_USE_MATH_DEFINES /D_CRT_SECURE_NO_WARNINGS "%s" /Fe:"%s" /Fo:"%s\\\\"\n' % (
            where.parent, studio, source, made, MADE), newline='\r\n')
        done = subprocess.run([os.environ.get('COMSPEC', 'cmd.exe'), '/c', str(script)], capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(done.stdout + done.stderr)
    return str(made)


compiled.program = program
