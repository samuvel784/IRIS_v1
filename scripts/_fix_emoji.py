"""Fix emoji/Unicode in all project .py files (exclude .venv) for cp1252 safety."""
import re
import os
from pathlib import Path

REPLACE = {
    # Emoji
    "\u2705": "[OK]",        # ✅
    "\u274C": "[FAIL]",      # ❌
    "\u26A0\uFE0F": "[!]",   # ⚠️
    "\u26A0": "[!]",         # ⚠ (no VS16)
    "\u2139\uFE0F": "[i]",   # ℹ️
    "\u1F527": "[TOOL]",     # 🔧
    "\u1F3A4": "[MIC]",      # 🎤
    "\u1F442": "[RECV]",     # 👂
    "\u1F4DE": "[CALL]",     # 📞
    "\u1F50A": "[PLAY]",     # 🔊
    "\u1F50C": "[PWR]",      # 🔌
    "\u1F504": "[RETRY]",    # 🔄
    "\u1F534": "[STOP]",     # 🔴
    "\u1F4BE": "[SAVE]",     # 💾
    "\u1F5D1\uFE0F": "[DEL]",# 🗑️
    "\u1F5D1": "[DEL]",      # 🗑 (no VS16)
    "\u1F40D": "[PY]",       # 🐍
    "\u1F489": "[PATCH]",    # 💉
    "\u1F310": "[WEB]",      # 🌐
    "\u1F3AF": "[TARGET]",   # 🎯
    "\u1F680": "[GO]",       # 🚀
    "\u1F4E5": "[IN]",       # 📥
    "\u1F6AB": "[NO]",       # 🚫
    "\u1F510": "[LOCK]",     # 🔐
    "\u1F4AC": "[CHAT]",     # 💬
    "\u1F4F7": "[PHOTO]",    # 📷
    "\u1F5A5\uFE0F": "[SCR]",# 🖥️
    "\u1F4E6": "[PKG]",      # 📦
    "\u1F4BB": "[DEV]",      # 💻
    "\u1F3C6": "[WIN]",      # 🏆
    "\u1F3B2": "[DICE]",     # 🎲
    "\u1F4D6": "[BOOK]",     # 📖
    "\u1F550": "[TIME]",     # 🕐
    "\u1F464": "[USER]",     # 👤
    "\u1F441\uFE0F": "[EYE]",# 👁️
    "\u1F3AD": "[MASK]",     # 🎭
    "\u1F50D": "[SEARCH]",   # 🔍
    "\u1F4F8": "[CAPTURE]",  # 📸
    "\u1F916": "[BOT]",      # 🤖
    "\u1F4E8": "[MAIL]",     # 📨
    "\u1F4CB": "[CLIP]",     # 📋
    "\u1F4CE": "[PIN]",      # 📎
    # Geometric / symbols
    "\u25C8": "<>",          # ◈
    "\u25C7": "<>",          # ◇
    "\u25CF": "*",           # ●
    "\u25CB": "o",           # ○
    "\u25B6\uFE0F": ">",     # ▶️
    "\u25B6": ">",           # ▶
    "\u25B8": ">",           # ▸
    "\u23ED\uFE0F": ">>",    # ⏭️
    # Arrows
    "\u2192": "->",          # →
    "\u2190": "<-",          # ←
    # Dashes
    "\u2014": "--",          # —
    "\u2013": "-",           # –
    "\u2212": "-",           # −
    # Other
    "\u2026": "...",         # …
    "\u00D7": "x",           # ×
    "\u2022": "*",           # •
    "\u2713": "[v]",         # ✓
    "\u2717": "[x]",         # ✗
    "\u26D4": "[NO]",        # ⛔
    "\u00B0": "deg",         # °
}

def fix_file(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"  SKIP {path.name}: {e}")
        return False
    
    changed = False
    for unicode_char, ascii_text in REPLACE.items():
        if unicode_char in text:
            text = text.replace(unicode_char, ascii_text)
            changed = True
    
    if changed:
        path.write_text(text, encoding="utf-8")
    return changed


def main():
    root = Path(r"K:\IRIS")
    # Files where emoji are data/GUI values, not console print() calls — skip
    SKIP_NAMES = {"ui.py", "file_controller.py"}
    fixed = []
    for pyfile in sorted(root.rglob("*.py")):
        if ".venv" in str(pyfile):
            continue
        if pyfile.name == "_fix_emoji.py":
            continue
        if pyfile.name in SKIP_NAMES:
            continue
        if fix_file(pyfile):
            fixed.append(pyfile.relative_to(root))
    
    print(f"\nFixed {len(fixed)} files:")
    for f in fixed:
        print(f"  {f}")


if __name__ == "__main__":
    main()
