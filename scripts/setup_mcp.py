"""
1-Command MCP & Skills Setup for Data Analyst Agent Skills.
Creates .venv, installs mcp-server/requirements.txt, registers `analyst-tools`
in Antigravity, Claude Desktop, or Cursor, and optionally installs all SKILL.md bundles.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = ROOT / ".venv"
REQ_FILE = ROOT / "mcp-server" / "requirements.txt"
SERVER_FILE = ROOT / "mcp-server" / "analyst_mcp.py"


def get_venv_python() -> Path:
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def get_client_config_paths() -> dict[str, Path]:
    home = Path.home()
    appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
    if platform.system() == "Windows":
        return {
            "antigravity": home / ".gemini" / "antigravity" / "mcp_config.json",
            "claude": appdata / "Claude" / "claude_desktop_config.json",
            "cursor": home / ".cursor" / "mcp.json",
        }
    return {
        "antigravity": home / ".gemini" / "antigravity" / "mcp_config.json",
        "claude": home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
        "cursor": home / ".cursor" / "mcp.json",
    }


def get_client_skills_dirs() -> dict[str, Path]:
    home = Path.home()
    return {
        "antigravity": home / ".gemini" / "antigravity" / "skills",
        "claude": home / ".claude" / "skills",
        "cursor": home / ".cursor" / "skills",
    }


def merge_config(config_path: Path, python_exe: Path) -> None:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}

    data.setdefault("mcpServers", {})
    data["mcpServers"]["analyst-tools"] = {
        "command": str(python_exe),
        "args": [str(SERVER_FILE)],
    }
    config_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[OK] Registered analyst-tools in: {config_path}")


def install_skills(target_dir: Path) -> list[str]:
    """Copy router and all core skill directories into a client's skills directory."""
    target_dir.mkdir(parents=True, exist_ok=True)
    skill_sources = [ROOT / "router" / "analyst-router"] + sorted(
        p for p in (ROOT / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").exists()
    )
    installed: list[str] = []
    for src in skill_sources:
        dest = target_dir / src.name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        installed.append(src.name)
    print(f"[OK] Installed {len(installed)} skills into: {target_dir}")
    return installed


def main() -> None:
    parser = argparse.ArgumentParser(description="Setup Data Analyst MCP Server & Skills")
    parser.add_argument("--client", choices=["antigravity", "claude", "cursor", "all"], default="antigravity")
    parser.add_argument("--skip-install", action="store_true", help="Skip .venv creation and pip install")
    parser.add_argument("--install-skills", action="store_true", help="Copy all SKILL.md bundles into client skills directory")
    parser.add_argument("--skills-dir", default="", help="Optional custom directory for --install-skills")
    args = parser.parse_args()

    venv_py = get_venv_python()
    if not args.skip_install:
        if not VENV_DIR.exists():
            print("[1/2] Creating virtual environment (.venv)...")
            subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])
        print("[2/2] Installing MCP server dependencies...")
        subprocess.check_call([str(venv_py), "-m", "pip", "install", "-r", str(REQ_FILE)])

    paths = get_client_config_paths()
    targets = list(paths.keys()) if args.client == "all" else [args.client]
    for client in targets:
        merge_config(paths[client], venv_py)

    if args.install_skills:
        if args.skills_dir:
            install_skills(Path(args.skills_dir))
        else:
            skills_dirs = get_client_skills_dirs()
            for client in targets:
                install_skills(skills_dirs[client])


if __name__ == "__main__":
    main()
