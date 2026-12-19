"""
Validate YAML frontmatter across all SKILL.md files in router/ and skills/.
Usage: python scripts/validate_skills.py
"""
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def validate_skill(path: Path) -> list[str]:
    errors = []
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return ["Missing opening YAML frontmatter '---'"]

    parts = text.split("---", 2)
    if len(parts) < 3:
        return ["Missing closing YAML frontmatter '---'"]

    try:
        meta = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        return [f"Invalid YAML: {exc}"]

    if not meta.get("name"):
        errors.append("Missing required field: 'name'")
    if not meta.get("description"):
        errors.append("Missing required field: 'description'")
    return errors


def main() -> None:
    skill_files = sorted(list((ROOT / "router").rglob("SKILL.md")) + list((ROOT / "skills").rglob("SKILL.md")))
    if not skill_files:
        print("No SKILL.md files found.")
        sys.exit(1)

    failed = 0
    for sf in skill_files:
        errs = validate_skill(sf)
        rel = sf.relative_to(ROOT)
        if errs:
            failed += 1
            print(f"[FAIL] {rel}: {'; '.join(errs)}")
        else:
            print(f"[PASS] {rel}")

    print(f"\nValidated {len(skill_files)} skills ({len(skill_files) - failed} passed, {failed} failed).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
