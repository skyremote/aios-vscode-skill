# aios-vscode-bypass

A shareable [Claude Code](https://claude.com/claude-code) **skill** that flips Claude
Code into **Bypass permissions** mode (a.k.a. YOLO / auto-approve) everywhere at
once — the **CLI**, the **desktop app**, and the **VS Code / Cursor / Windsurf**
extension — in a single command.

## Why this exists

"Bypass permissions" is configured in two unrelated places, and the second one trips
everyone up:

1. The **CLI and desktop app** read `permissions.defaultMode` from `~/.claude/settings.json`.
2. The **IDE extension ignores that file** for its mode, keeps its *own* settings, and
   even **hides** "Bypass permissions" from the Modes picker until you flip an
   extension toggle.

So if you only edit `~/.claude/settings.json`, the CLI bypasses while your editor keeps
prompting — looks broken, isn't. This skill sets **both** correctly so all three agree.

## ⚠️ Read this first

Bypass mode skips the approval prompt for **every** action — file edits, shell
commands (including `rm`), and outbound network calls. The editor's own toggle is
labelled *"Recommended only for sandboxes with no internet access."* On a normal,
internet-connected machine you're trading the safety net for speed. Your call — but
make it deliberately. You can always drop to a safer mode per-session with
**Shift+Tab**, and you can fully undo this with `--revert` (below).

## Quick use (no install)

```bash
git clone https://github.com/skyremote/aios-vscode-skill.git
cd aios-vscode-skill
python3 scripts/setup_bypass_mode.py --dry-run   # preview — writes nothing
python3 scripts/setup_bypass_mode.py             # apply
```

Then: restart the CLI/desktop app, and in your editor run **Developer: Reload Window**.

## Install as a Claude Code skill (so you can just ask for it)

Drop the folder into your global skills directory and Claude will offer it whenever you
ask to "stop asking for permission", "always allow", "bypass permissions", etc.

```bash
git clone https://github.com/skyremote/aios-vscode-skill.git \
  ~/.claude/skills/aios-vscode-bypass
```

(or copy the folder into `~/.claude/skills/aios-vscode-bypass/`). The skill lives in
`SKILL.md`; the logic is in `scripts/setup_bypass_mode.py`.

## What it changes

`~/.claude/settings.json` (CLI + desktop):

| Key | Value |
|---|---|
| `permissions.defaultMode` | `"bypassPermissions"` |
| `skipDangerousModePermissionPrompt` | `true` |

Each detected editor's user `settings.json` (VS Code, VS Code Insiders, Cursor,
Windsurf, VSCodium):

| Key | Value |
|---|---|
| `claudeCode.allowDangerouslySkipPermissions` | `true` |
| `claudeCode.initialPermissionMode` | `"bypassPermissions"` |

Everything is **merged** into existing files — nothing else is touched. A `.bak-bypass`
backup is written next to any file before it's changed. Re-running is safe (idempotent).

## Undo

```bash
python3 scripts/setup_bypass_mode.py --revert
```

Removes the keys above, returning every surface to normal prompting. Then restart the
CLI/desktop app and reload your editor window.

## How it works

Pure-stdlib Python, cross-platform (macOS / Linux / Windows). It locates each editor's
config directory per-OS, tolerates JSON-with-comments (JSONC) editor settings, and only
rewrites a file when a real change is needed.

## Troubleshooting

- **Option still missing after reload** — old extension version, or a project
  `.claude/settings.json` / admin `managed-settings.json` is setting
  `disableBypassPermissionsMode: "disable"`. Managed/admin settings win.
- **Want it per-project instead of global** — put `permissions.defaultMode` in that
  repo's `.claude/settings.json`.

## License

MIT — do whatever you like with it.
