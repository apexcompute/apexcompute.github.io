import shutil, time
from pathlib import Path

time.sleep(45)
Path("dist").mkdir(exist_ok=True)
shutil.copy("notes.py", "dist/notes.py")
print("build ok: dist/notes.py (45 s)")
