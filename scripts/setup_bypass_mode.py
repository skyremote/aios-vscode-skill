#!/usr/bin/env python3
"""
Configure Claude Code to always start in "Bypass permissions" mode.

There are two independent surfaces that each need their own setting:

  1. CLI + desktop app  -> ~/.claude/settings.json
       permissions.defaultMode      = "bypassPermissions"
       skipDangerousModePermissionPrompt = true   (so the one-time warning
                                                   dialog doesn't block startup)

  2. IDE extensions     -> each editor's own user settings.json
       claudeCode.allowDangerouslySkipPermissions = true   (un-hides the option)
       claudeCode.initialPermissionMode           = "bypassPermissions"
     The IDE extension deliberately ignores defaultMode from ~/.claude/settings.json,
     which is why this second step is required and easy to miss.

Everything is MERGED into existing files - nothing else is overwritten. A backup
(<file>.bak-bypass) is written before any change. Editor settings files that use
JSON-with-comments (JSONC) are handled; comments are preserved on a no-op and only
stripped if a real change is written (the backup keeps the original).

Usage:
  python3 setup_bypass_mode.py            # apply everywhere it can
  python3 setup_bypass_mode.py --dry-run  # report what would change, write nothing
  python3 setup_bypass_mode.py --revert    # undo: return all surfaces to default
"""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

# Editor display name -> config-folder name (same folder name on every OS).
EDITORS = {
    "VS Code": "Code",
    "VS Code Insiders": "Code - Insiders",
    "Cursor": "Cursor",
    "Windsurf": "Windsurf",
    "VSCodium": "VSCodium",
}


def editor_base_dir() -> Path:
    """Root that contains each editor's config folder, per OS."""
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
    return Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments (string-aware) and trailing commas."""
    out = []
    i, n = 0, len(text)
    in_str = False
    quote = ""
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                in_str = False
            i += 1
            continue
        if c in ('"', "'"):
            in_str, quote = True, c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def load_json(path: Path):
    """Return (data, had_comments). Empty/missing file -> ({}, False)."""
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}, False
    raw = path.read_text(encoding="utf-8")
    try:
        return json.loads(raw), False
    except json.JSONDecodeError:
        return json.loads(strip_jsonc(raw)), True


def write_json(path: Path, data, indent: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, str(path) + ".bak-bypass")
    path.write_text(json.dumps(data, indent=indent) + "\n", encoding="utf-8")


def apply_changes(data: dict, revert: bool) -> bool:
    """Mutate the Claude CLI/desktop settings dict. Return True if it changed."""
    changed = False
    perms = data.setdefault("permissions", {})
    if revert:
        for container, key in ((perms, "defaultMode"), (data, "skipDangerousModePermissionPrompt")):
            if key in container:
                del container[key]
                changed = True
    else:
        if perms.get("defaultMode") != "bypassPermissions":
            perms["defaultMode"] = "bypassPermissions"
            changed = True
        if data.get("skipDangerousModePermissionPrompt") is not True:
            data["skipDangerousModePermissionPrompt"] = True
            changed = True
    return changed


def apply_editor(data: dict, revert: bool) -> bool:
    """Mutate an editor's settings dict. Return True if it changed."""
    keys = ("claudeCode.allowDangerouslySkipPermissions", "claudeCode.initialPermissionMode")
    changed = False
    if revert:
        for k in keys:
            if k in data:
                del data[k]
                changed = True
    else:
        desired = {
            "claudeCode.allowDangerouslySkipPermissions": True,
            "claudeCode.initialPermissionMode": "bypassPermissions",
        }
        for k, v in desired.items():
            if data.get(k) != v:
                data[k] = v
                changed = True
    return changed


def handle(path: Path, mutate, indent: int, dry_run: bool, revert: bool, label: str):
    try:
        data, had_comments = load_json(path)
    except (json.JSONDecodeError, OSError) as e:
        print(f"  [skip] {label}: could not read {path} ({e})")
        return
    before = json.dumps(data, sort_keys=True)
    changed = mutate(data, revert)
    if not changed:
        state = "already default" if revert else "already set"
        print(f"  [ok]   {label}: {state}")
        return
    if dry_run:
        print(f"  [would {'revert' if revert else 'update'}] {label}: {path}")
        return
    note = "  (comments stripped; original in .bak-bypass)" if had_comments else ""
    write_json(path, data, indent)
    print(f"  [{'reverted' if revert else 'updated'}] {label}: {path}{note}")
    _ = before  # reserved for future diff output


def main() -> int:
    ap = argparse.ArgumentParser(description="Set Claude Code to always bypass permissions.")
    ap.add_argument("--dry-run", action="store_true", help="report changes, write nothing")
    ap.add_argument("--revert", action="store_true", help="undo: restore default prompting")
    args = ap.parse_args()

    mode = "REVERT" if args.revert else ("DRY-RUN" if args.dry_run else "APPLY")
    print(f"Claude Code bypass-permissions setup [{mode}]\n")

    print("CLI + desktop app:")
    handle(Path.home() / ".claude" / "settings.json", apply_changes, 2,
           args.dry_run, args.revert, "~/.claude/settings.json")

    print("\nIDE extensions:")
    base = editor_base_dir()
    found_any = False
    for name, folder in EDITORS.items():
        user_dir = base / folder / "User"
        if not user_dir.exists():
            continue
        found_any = True
        handle(user_dir / "settings.json", apply_editor, 4,
               args.dry_run, args.revert, name)
    if not found_any:
        print("  [none]  No supported editor config found (VS Code / Cursor / Windsurf / VSCodium).")

    if not args.dry_run:
        print("\nNext step: fully restart the Claude Code CLI/desktop app, and in your")
        print("editor run  Developer: Reload Window  for the change to take effect.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
