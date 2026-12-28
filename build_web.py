"""Web版を docs フォルダに作る: python build_web.py"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
SOURCE = ROOT / "web_build" / "card_game"
FILES = ["main.py", "game.py", "cards.py", "icons.py", "sounds.py"]

shutil.rmtree(SOURCE.parent, ignore_errors=True)
SOURCE.mkdir(parents=True)
for name in FILES:  # ゲームに必要なものだけを入れる
    shutil.copy(ROOT / name, SOURCE / name)
shutil.copytree(ROOT / "fonts", SOURCE / "fonts")
subprocess.run([sys.executable, "-m", "pygbag", "--build", str(SOURCE)], check=True)
shutil.copytree(SOURCE / "build" / "web", ROOT / "docs", dirs_exist_ok=True)
print("docs フォルダに作成しました")
