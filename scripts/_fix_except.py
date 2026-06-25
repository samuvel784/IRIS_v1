"""Add print warnings to empty except blocks across the project."""
from pathlib import Path


def fix_file(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    changed = False
    
    lines = text.split("\n")
    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # Pattern: "except X: pass" on one line
        if stripped.startswith("except ") and stripped.endswith(": pass") and "import " not in stripped and "print(" not in stripped:
            indent = line[:len(line) - len(line.lstrip())]
            base = stripped[:-6]  # remove ": pass"
            new_lines.append(f'{indent}{base}')
            new_lines.append(f'{indent}    print("[WARN] {path.name}:{i+1} {stripped}")')
            new_lines.append(f'{indent}    pass')
            changed = True
            i += 1
            continue
        
        # Pattern: except X:\n (with blank lines) \n<indent>pass
        if stripped.startswith("except ") and stripped.endswith(":") and "import " not in stripped and "print(" not in stripped:
            # Look ahead for the first non-empty line
            j = i + 1
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j < len(lines) and lines[j].strip() == "pass":
                indent = lines[j][:len(lines[j]) - len(lines[j].lstrip())]
                new_lines.append(line)
                new_lines.append(f'{indent}print("[WARN] {path.name}:{i+1} {stripped}")')
                new_lines.append(lines[j])
                changed = True
                i = j + 1
                continue
        
        new_lines.append(line)
        i += 1
    
    if changed:
        path.write_text("\n".join(new_lines), encoding="utf-8")
    return changed


def main():
    root = Path(r"K:\IRIS")
    fixed = []
    for pyfile in sorted(root.rglob("*.py")):
        if ".venv" in str(pyfile):
            continue
        if pyfile.name in ("_fix_emoji.py", "_fix_except.py"):
            continue
        if fix_file(pyfile):
            fixed.append(pyfile)
    
    print(f"Fixed {len(fixed)} files:")
    for f in fixed:
        print(f"  {f.relative_to(root)}")


if __name__ == "__main__":
    main()
