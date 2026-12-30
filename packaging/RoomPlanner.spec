# PyInstaller build recipe, shared by build_linux.sh, build_windows.bat and the GitHub workflow.
# It packs Python, Qt, the program, its small pictures and the src/templates/ folder into ONE executable file.
# Paths are relative to this file, so the build can be started from any folder.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))
SRC = os.path.join(ROOT, 'src')

a = Analysis(
    [os.path.join(SRC, 'room_planner.py')],
    pathex=[SRC],
    datas=[(os.path.join(SRC, 'templates'), 'templates'),
           *((os.path.join(SRC, f'{name}.png'), '.') for name in ('check', 'up', 'down'))],
    excludes=['tkinter', 'unittest', 'pydoc', 'PySide6.QtNetwork', 'PySide6.QtQml',
              'PySide6.QtQuick', 'PySide6.QtWebEngineCore', 'PySide6.QtMultimedia', 'PySide6.Qt3DCore'],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='RoomPlanner',
    console=False,      # no terminal window
    upx=False,
    strip=False,
)
