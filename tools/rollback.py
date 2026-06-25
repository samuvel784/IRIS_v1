import json
import os
import shutil
from datetime import datetime
from typing import Optional

PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKUP_DIR = os.path.join(PROJECT_DIR, "backups")


def _ensure_backup_dir():
    os.makedirs(BACKUP_DIR, exist_ok=True)


def create_snapshot(path: str, label: str = "") -> dict:
    if not os.path.exists(path):
        return {"error": f"Path does not exist: {path}"}
    _ensure_backup_dir()
    abs_path = os.path.abspath(path)
    base_name = os.path.basename(abs_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = f"_{_sanitize_snapshot_id(label)}" if label else ""
    snapshot_name = f"{base_name}_{timestamp}{safe_label}"
    dest = os.path.join(BACKUP_DIR, snapshot_name)
    try:
        if os.path.isdir(abs_path):
            shutil.copytree(abs_path, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "node_modules", ".next", "build", "dist", "*.pyc"))
        else:
            shutil.copy2(abs_path, dest)
        manifest = {
            "snapshot_id": snapshot_name,
            "original_path": abs_path,
            "created": datetime.now().isoformat(),
            "label": label,
            "is_directory": os.path.isdir(abs_path),
        }
        with open(os.path.join(BACKUP_DIR, f"{snapshot_name}.json"), "w") as f:
            json.dump(manifest, f, indent=2)
        return {"snapshot_id": snapshot_name, "path": dest, "size": _dir_size(dest) if os.path.isdir(dest) else os.path.getsize(dest)}
    except Exception as e:
        return {"error": str(e)}


def list_snapshots(path: Optional[str] = None) -> dict:
    _ensure_backup_dir()
    snapshots = []
    for entry in os.listdir(BACKUP_DIR):
        if entry.endswith(".json"):
            try:
                with open(os.path.join(BACKUP_DIR, entry)) as f:
                    manifest = json.load(f)
                if path is None or os.path.abspath(path) == manifest.get("original_path"):
                    snapshots.append(manifest)
            except (json.JSONDecodeError, FileNotFoundError):
                pass
    snapshots.sort(key=lambda s: s.get("created", ""), reverse=True)
    return {"snapshots": snapshots, "count": len(snapshots)}


def _sanitize_snapshot_id(snapshot_id: str) -> str:
    return "".join(c for c in snapshot_id if c.isalnum() or c in "_-.") or "_corrupted"

def restore_snapshot(snapshot_id: str) -> dict:
    safe_id = _sanitize_snapshot_id(snapshot_id)
    if not safe_id:
        return {"error": f"Invalid snapshot_id: {snapshot_id}"}
    manifest_path = os.path.join(BACKUP_DIR, f"{safe_id}.json")
    source = os.path.join(BACKUP_DIR, safe_id)
    if not os.path.exists(manifest_path) or not os.path.exists(source):
        return {"error": f"Snapshot not found: {snapshot_id}"}
    try:
        with open(manifest_path) as f:
            manifest = json.load(f)
        target = manifest["original_path"]
        target_abs = os.path.abspath(target)
        if not target_abs.startswith(str(PROJECT_DIR)):
            return {"error": "Security policy: restore target is outside the project directory"}
        if os.path.exists(target):
            backup_path = target + ".pre_restore"
            if os.path.isdir(target):
                shutil.copytree(target, backup_path, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "node_modules", ".next", "build", "dist", "*.pyc"))
            else:
                shutil.copy2(target, backup_path)
        if os.path.isdir(source) if os.path.exists(source) else manifest.get("is_directory", True):
            if os.path.exists(target):
                shutil.rmtree(target)
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        return {"success": True, "snapshot_id": snapshot_id, "restored_to": target}
    except Exception as e:
        return {"error": str(e)}


def delete_snapshot(snapshot_id: str) -> dict:
    safe_id = _sanitize_snapshot_id(snapshot_id)
    if not safe_id:
        return {"error": f"Invalid snapshot_id: {snapshot_id}"}
    manifest_path = os.path.join(BACKUP_DIR, f"{safe_id}.json")
    source = os.path.join(BACKUP_DIR, safe_id)
    deleted = []
    for p in [manifest_path, source]:
        if os.path.exists(p):
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
                deleted.append(p)
            except Exception as e:
                return {"error": str(e)}
    return {"deleted": deleted, "count": len(deleted)}


def _dir_size(path: str) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        for f in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total
