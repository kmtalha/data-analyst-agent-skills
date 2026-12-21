"""
Self-contained Executive Report Numeric Verifier & PII Leak Scanner (Stdlib-Only).
Bundled directly inside skills/analysis-auditor/scripts/ so 1-line `npx skills add` works standalone.

Usage:
  python skills/analysis-auditor/scripts/audit_report.py analysis/EXECUTIVE_REPORT.md --summary analysis/state/03_eda_summary.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

# Inline PII leak scanners for free-text reports
TEXT_EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")
TEXT_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
TEXT_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,5}|01[3-9]\d{8}|\(\d{3}\)\s?\d{3}-\d{4})(?!\w)"
)

# Report number extraction
MULTIPLIERS = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}
CURRENCY_PREFIX = r"(?:BDT|USD|EUR|GBP|INR|[$€£৳])\s*"
REPORT_NUM_RE = re.compile(
    rf"(?<![\w/.])"
    rf"(?P<currency>{CURRENCY_PREFIX})?"
    rf"(?P<sign>[-+])?"
    rf"(?P<num>\d{{1,3}}(?:,\d{{3}})+|\d+)"
    rf"(?P<frac>\.\d+)?"
    rf"(?P<suffix>[KMBTkmbt](?![a-zA-Z]))?"
    rf"(?P<pct>%)?"
    rf"(?![\w])"
)


def _collect_json_numbers(obj: Any, out: set[float]) -> None:
    """Recursively collect numeric values from parsed JSON (preserving signs)."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        if math.isfinite(obj):
            out.add(float(obj))
        return
    if isinstance(obj, str):
        s = obj.strip()
        m = re.fullmatch(
            rf"(?:{CURRENCY_PREFIX})?(?P<sign>[-+])?(?P<num>\d{{1,3}}(?:,\d{{3}})+|\d+)(?P<frac>\.\d+)?(?P<suffix>[KMBTkmbt])?(?P<pct>%)?",
            s,
        )
        if m:
            val = float((m.group("sign") or "") + m.group("num").replace(",", "") + (m.group("frac") or ""))
            if m.group("suffix"):
                val *= MULTIPLIERS[m.group("suffix").lower()]
            out.add(val)
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _collect_json_numbers(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_json_numbers(item, out)


def _clean_markdown_for_audit(text: str) -> str:
    """Remove code blocks, inline code, link URLs, raw PII spans, ISO dates, and heading/list numbering."""
    cleaned = re.sub(r"```[\s\S]*?```", " ", text)
    cleaned = re.sub(r"`[^`]+`", " ", cleaned)
    cleaned = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", cleaned)
    cleaned = TEXT_EMAIL_RE.sub(" ", cleaned)
    cleaned = TEXT_SSN_RE.sub(" ", cleaned)
    cleaned = TEXT_PHONE_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\b\d{4}[-/]\d{2}[-/]\d{2}\b", " ", cleaned)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*\d+[.)]\s+", "", cleaned)
    return cleaned


def _matches_any_summary_value(
    reported_val: float,
    decimals: int,
    scale: float,
    is_pct: bool,
    summary_values: set[float],
    rel_tol: float,
    abs_tol: float,
) -> bool:
    """Check if a reported number matches any verified summary number (preserving sign & rounding)."""
    for s in summary_values:
        if reported_val != 0 and s != 0 and (reported_val < 0) != (s < 0):
            continue

        candidates = [s]
        if is_pct and -1.0 <= s <= 1.0:
            candidates.append(s * 100.0)

        for cand in candidates:
            if math.isclose(reported_val, cand, rel_tol=rel_tol, abs_tol=abs_tol):
                return True
            scaled_cand = cand / scale
            scaled_rep = reported_val / scale
            if math.isclose(round(scaled_cand, decimals), scaled_rep, rel_tol=0.0, abs_tol=1e-9):
                return True
    return False


def _redact_sample(raw: str) -> str:
    if "@" in raw:
        local, domain = raw.split("@", 1)
        return f"{local[:1]}***@{domain}"
    if len(raw) <= 4:
        return "***"
    return f"{raw[:2]}***{raw[-2:]}"


def scan_pii_leaks(text: str) -> list[dict[str, str]]:
    """Scan report or log text for unmasked PII leaks (emails, phone numbers, SSNs)."""
    leaks: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for kind, pattern in (
        ("email", TEXT_EMAIL_RE),
        ("ssn", TEXT_SSN_RE),
        ("phone", TEXT_PHONE_RE),
    ):
        for match in pattern.finditer(text):
            val = match.group(0)
            if "MASKED_" in val:
                continue
            key = (kind, val)
            if key not in seen:
                seen.add(key)
                leaks.append({"type": kind, "redacted_sample": _redact_sample(val)})
    return leaks


# Hardcoded local path detector inside Power BI TMDL / Power Query files
HARDCODED_FILE_CONTENTS_RE = re.compile(
    r'File\.Contents\(\s*"(?:[A-Za-z]:\\|/(?:Users|home)/)[^"]+"\s*\)',
    re.IGNORECASE,
)
CHART_COUNT_CLAIM_RE = re.compile(
    r"\b(\d+)\s+(?:high-?dpi\s+)?(?:png\s+)?charts?\b",
    re.IGNORECASE,
)
AI_BOILERPLATE_RE = re.compile(
    r"(Suggested\s+GitHub(?:\s+Repository)?\s+Topics|DEV_WALKTHROUGH\.md|\[Insert\s+Screenshot[^\]]*\])",
    re.IGNORECASE,
)
DASHBOARD_IMG_RE = re.compile(
    r"!\[[^\]]*\]\([^)]*(?:dashboard|powerbi|pbi)[^)]*\.(?:png|jpg|jpeg|gif|webp)\)",
    re.IGNORECASE,
)


def audit_artifacts(
    charts_dir: str = "",
    charts_script: str = "",
    readme_path: str = "",
    powerbi_dir: str = "",
) -> dict[str, Any]:
    """Verify chart reproducibility, README gallery/hygiene/count consistency, and portable Power BI paths."""
    issues: list[str] = []
    orphan_charts: list[str] = []
    missing_from_readme: list[str] = []
    readme_count_mismatches: list[str] = []
    hardcoded_pbi_paths: list[str] = []
    public_hygiene_flags: list[str] = []
    chart_files: list[str] = []

    rm_text = ""
    if readme_path:
        rm_path = Path(readme_path)
        if not rm_path.exists():
            issues.append(f"README file not found: {readme_path}")
        else:
            rm_text = rm_path.read_text(encoding="utf-8", errors="ignore")
            for bm in AI_BOILERPLATE_RE.finditer(rm_text):
                flag = f"README contains public-hygiene / AI-boilerplate artifact: '{bm.group(1)}'"
                if flag not in public_hygiene_flags:
                    public_hygiene_flags.append(flag)
            if (rm_path.parent / "DEV_WALKTHROUGH.md").exists():
                public_hygiene_flags.append(
                    "DEV_WALKTHROUGH.md found in public repository root (move private study notes to gitignored ./analysis/)."
                )
            for fake_script in sorted(rm_path.parent.rglob("*dashboard_preview*.py")):
                public_hygiene_flags.append(
                    f"Fake Python dashboard preview script detected ({fake_script.name}); capture real Power BI Desktop screenshots instead."
                )

    if charts_dir:
        cdir = Path(charts_dir)
        if not cdir.exists():
            issues.append(f"Charts directory not found: {charts_dir}")
        else:
            all_imgs = sorted(
                p.name for p in cdir.iterdir()
                if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".svg"}
            )
            chart_files = [
                f for f in all_imgs
                if not re.match(r"^(dashboard|powerbi|pbi)_", f, re.IGNORECASE)
            ]

            if charts_script:
                cs_path = Path(charts_script)
                if not cs_path.exists():
                    issues.append(f"Charts script not found: {charts_script}")
                else:
                    script_text = cs_path.read_text(encoding="utf-8", errors="ignore")
                    for fname in chart_files:
                        stem = Path(fname).stem
                        if fname not in script_text and stem not in script_text:
                            orphan_charts.append(fname)

            if rm_text:
                for fname in all_imgs:
                    if fname not in rm_text:
                        missing_from_readme.append(fname)
                actual_chart_count = len(chart_files)
                for match in CHART_COUNT_CLAIM_RE.finditer(rm_text):
                    claimed = int(match.group(1))
                    if claimed != actual_chart_count and claimed != len(all_imgs):
                        readme_count_mismatches.append(
                            f"README claims '{match.group(0)}' but found {actual_chart_count} analytical charts ({len(all_imgs)} total images)"
                        )

    if powerbi_dir:
        pdir = Path(powerbi_dir)
        if not pdir.exists():
            issues.append(f"Power BI directory not found: {powerbi_dir}")
        else:
            for ext in ("*.tmdl", "*.pq", "*.m"):
                for fp in sorted(pdir.rglob(ext)):
                    text = fp.read_text(encoding="utf-8", errors="ignore")
                    for m in HARDCODED_FILE_CONTENTS_RE.finditer(text):
                        hardcoded_pbi_paths.append(f"{fp.name}: {m.group(0)}")
            if rm_text and list(pdir.rglob("*.pbip")) and not DASHBOARD_IMG_RE.search(rm_text):
                public_hygiene_flags.append(
                    "Power BI .pbip project exists but README.md embeds zero dashboard preview screenshots."
                )

    passed = not (
        issues
        or orphan_charts
        or missing_from_readme
        or readme_count_mismatches
        or hardcoded_pbi_paths
        or public_hygiene_flags
    )
    return {
        "status": "PASS" if passed else "REVIEW_REQUIRED",
        "chart_count": len(chart_files),
        "orphan_charts_missing_from_script": orphan_charts,
        "images_missing_from_readme": missing_from_readme,
        "readme_count_mismatches": readme_count_mismatches,
        "hardcoded_powerbi_paths": hardcoded_pbi_paths,
        "public_hygiene_flags": public_hygiene_flags,
        "issues": issues,
    }


def audit_report(
    report_md_path: str,
    summary_json_path: str,
    check_pii: bool = True,
    rel_tol: float = 1e-3,
    abs_tol: float = 0.05,
    charts_dir: str = "",
    charts_script: str = "",
    readme_path: str = "",
    powerbi_dir: str = "",
) -> dict[str, Any]:
    """Cross-check report numbers against verified JSON state and scan for raw PII leaks."""
    rep_path = Path(report_md_path)
    sum_path = Path(summary_json_path)

    if not rep_path.exists() or not sum_path.exists():
        return {"error": "Report or summary JSON file not found."}

    report_text = rep_path.read_text(encoding="utf-8")
    try:
        summary_data = json.loads(sum_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"error": f"Invalid JSON in summary file: {exc}"}

    summary_values: set[float] = set()
    _collect_json_numbers(summary_data, summary_values)

    cleaned_report = _clean_markdown_for_audit(report_text)
    unverified: list[str] = []
    checked_count = 0

    for m in REPORT_NUM_RE.finditer(cleaned_report):
        raw_token = m.group(0).strip()
        currency = m.group("currency")
        sign = m.group("sign") or ""
        num_str = m.group("num").replace(",", "")
        frac = m.group("frac") or ""
        suffix = m.group("suffix")
        pct = m.group("pct")

        has_metric_marker = bool(currency or frac or suffix or pct or sign == "-")

        if not has_metric_marker and len(num_str) == 1:
            continue

        if not has_metric_marker and "," not in m.group("num") and len(num_str) == 4:
            yr = int(num_str)
            if 1990 <= yr <= 2099:
                continue

        base_val = float(sign + num_str + frac)
        scale = MULTIPLIERS[suffix.lower()] if suffix else 1.0
        reported_val = base_val * scale
        decimals = len(frac) - 1 if frac else 0

        checked_count += 1
        if not _matches_any_summary_value(
            reported_val=reported_val,
            decimals=decimals,
            scale=scale,
            is_pct=bool(pct),
            summary_values=summary_values,
            rel_tol=rel_tol,
            abs_tol=abs_tol,
        ):
            if raw_token not in unverified:
                unverified.append(raw_token)

    pii_leaks = scan_pii_leaks(report_text) if check_pii else []

    artifact_result: dict[str, Any] | None = None
    if any((charts_dir, charts_script, readme_path, powerbi_dir)):
        artifact_result = audit_artifacts(
            charts_dir=charts_dir,
            charts_script=charts_script,
            readme_path=readme_path,
            powerbi_dir=powerbi_dir,
        )

    artifacts_ok = artifact_result is None or artifact_result.get("status") == "PASS"
    passed = not unverified and not pii_leaks and artifacts_ok

    result: dict[str, Any] = {
        "status": "PASS" if passed else "REVIEW_REQUIRED",
        "checked_report": str(rep_path),
        "verified_against": str(sum_path),
        "checked_number_count": checked_count,
        "unverified_numbers": sorted(unverified),
        "pii_leaks": pii_leaks,
    }
    if artifact_result is not None:
        result["artifact_audit"] = artifact_result
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit Executive Report numbers against verified EDA JSON, scan for PII leaks, and verify artifact reproducibility."
    )
    parser.add_argument("report", help="Path to EXECUTIVE_REPORT.md")
    parser.add_argument("--summary", required=True, help="Path to 03_eda_summary.json")
    parser.add_argument("--rel-tol", type=float, default=1e-3, help="Relative numeric tolerance (default: 0.001)")
    parser.add_argument("--abs-tol", type=float, default=0.05, help="Absolute numeric tolerance (default: 0.05)")
    parser.add_argument("--skip-pii-check", action="store_true", help="Skip scanning report text for raw PII leaks")
    parser.add_argument("--charts-dir", default="", help="Optional charts/images directory to verify reproducibility")
    parser.add_argument("--charts-script", default="", help="Optional chart generation script (e.g. src/generate_charts.py)")
    parser.add_argument("--readme", default="", help="Optional README.md to verify chart references and counts")
    parser.add_argument("--powerbi-dir", default="", help="Optional Power BI folder to detect hardcoded local paths")
    args = parser.parse_args()

    result = audit_report(
        report_md_path=args.report,
        summary_json_path=args.summary,
        check_pii=not args.skip_pii_check,
        rel_tol=args.rel_tol,
        abs_tol=args.abs_tol,
        charts_dir=args.charts_dir,
        charts_script=args.charts_script,
        readme_path=args.readme,
        powerbi_dir=args.powerbi_dir,
    )

    if "error" in result:
        print(f"[ERROR] {result['error']}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, indent=2))
    sys.exit(0 if result.get("status") == "PASS" else 1)


if __name__ == "__main__":
    main()
