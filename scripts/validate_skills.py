"""
Validate YAML frontmatter across all SKILL.md files in skills/ and verify .agents/skills.json.
Usage: python scripts/validate_skills.py
"""
import json
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def validate_skill(path: Path) -> tuple[str, list[str]]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return "", ["Missing opening YAML frontmatter '---'"]

    parts = text.split("---", 2)
    if len(parts) < 3:
        return "", ["Missing closing YAML frontmatter '---'"]

    try:
        meta = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        return "", [f"Invalid YAML: {exc}"]

    name = str(meta.get("name", "")).strip()
    if not name:
        errors.append("Missing required field: 'name'")
    elif name != path.parent.name:
        errors.append(f"Frontmatter name '{name}' does not match folder '{path.parent.name}'")
    if not meta.get("description"):
        errors.append("Missing required field: 'description'")
    return name, errors


def main() -> None:
    skill_files = sorted((ROOT / "skills").rglob("SKILL.md"))
    if not skill_files:
        print("No SKILL.md files found.")
        sys.exit(1)

    failed = 0
    seen_names: set[str] = set()
    for sf in skill_files:
        name, errs = validate_skill(sf)
        if name:
            if name in seen_names:
                errs.append(f"Duplicate skill name: '{name}'")
            seen_names.add(name)

        rel = sf.relative_to(ROOT)
        if errs:
            failed += 1
            print(f"[FAIL] {rel}: {'; '.join(errs)}")
        else:
            print(f"[PASS] {rel}")

    agents_cfg = ROOT / ".agents" / "skills.json"
    if agents_cfg.exists():
        try:
            cfg = json.loads(agents_cfg.read_text(encoding="utf-8"))
            if not isinstance(cfg.get("entries"), list) or not cfg["entries"]:
                failed += 1
                print("[FAIL] .agents/skills.json: 'entries' must be a non-empty list")
            else:
                print("[PASS] .agents/skills.json")
        except json.JSONDecodeError as exc:
            failed += 1
            print(f"[FAIL] .agents/skills.json: Invalid JSON ({exc})")

    print(f"\nValidated {len(skill_files)} skills ({len(skill_files) - failed} passed, {failed} failed).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
