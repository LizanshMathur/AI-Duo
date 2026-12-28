#!/usr/bin/env python3
"""Fail closed unless the recorded gates cover the current checkout."""
import argparse
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = [f"R{i:02}" for i in range(1, 19)]
EVIDENCE = ("IMPLEMENTATION_STATUS.md", "REAL_MODEL_REPORT.md", "RELEASE_REPORT.md")
REQUIRED = ("README.md", "AGENTS.md", "START_HERE.md", "CONTRIBUTING.md", "SECURITY.md", "PRIVACY.md",
            "CHANGELOG.md", "THIRD_PARTY_NOTICES.md", "LICENSE", "requirements.txt", ".gitignore",
            "app.py", "docs/USER_GUIDE.md", ".github/workflows/check.yml")
TRACKED_INPUTS = ("aiduo", "web", "skills", "tests", "scripts", ".github", "docs")


def fingerprint():
    paths = {ROOT / name for name in REQUIRED}
    paths.update(path for folder in TRACKED_INPUTS for path in (ROOT / folder).rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts and not path.name.startswith(".DS_Store")
                 and not (folder == "docs" and path.name in EVIDENCE))
    checksum = hashlib.sha256()
    for path in sorted(paths):
        if path.is_file():
            key = path.relative_to(ROOT).as_posix()
            checksum.update(key.encode("utf-8") + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return checksum.hexdigest()


def verify():
    failures = []
    current = fingerprint()
    for artifact in (*REQUIRED, *(f"docs/{report}" for report in EVIDENCE)):
        path = ROOT / artifact
        if not path.is_file() or not path.stat().st_size:
            failures.append(f"Missing artifact {artifact}")
    status_path = ROOT / "docs" / EVIDENCE[0]
    rows = {}
    if status_path.is_file():
        for line in status_path.read_text(encoding="utf-8").splitlines():
            match = re.fullmatch(r"\| (R\d{2}) \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", line)
            if match:
                gate, status, _, evidence, date = match.groups()
                if gate in rows:
                    failures.append(f"Duplicate evidence for {gate}")
                rows[gate] = (status.strip(), evidence.strip(), date.strip())
    for gate in GATES:
        status, evidence, date = rows.get(gate, ("MISSING", "", ""))
        if status != "PASS":
            failures.append(f"{gate} {status}")
        elif not evidence or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            failures.append(f"{gate} lacks dated evidence")
    real = ROOT / "docs" / EVIDENCE[1]
    if real.is_file():
        body = real.read_text(encoding="utf-8")
        matrix = {(case, mode) for case in ("B01", "B02", "B03") for mode in ("Fast", "Balanced", "Deep")}
        matrix.update((case, "Balanced") for case in ("B04", "B05", "B06", "B07"))
        passed = set(re.findall(r"^\| (B\d{2}) \| (Fast|Balanced|Deep) \| PASS \|", body, re.M))
        if f"Source fingerprint `{current}`" not in body:
            failures.append("Real benchmark evidence does not cover the current checkout")
        if "Status **PASS**" not in body or not matrix <= passed:
            failures.append(f"Real benchmark matrix incomplete or failing ({len(matrix & passed)}/{len(matrix)} pass)")
    report = ROOT / "docs" / EVIDENCE[2]
    if report.is_file():
        body = report.read_text(encoding="utf-8")
        attested = re.search(r"^Source fingerprint `([a-f0-9]{64})`$", body, re.M)
        if not attested or attested[1] != current:
            failures.append("Release evidence is missing its current checkout fingerprint")
    for name in ("LICENSE", "SECURITY.md"):
        if (ROOT / name).is_file() and re.search(r"<year>|<copyright holder>|TODO", (ROOT / name).read_text()):
            failures.append(f"Unresolved release text in {name}")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fingerprint", action="store_true")
    args = parser.parse_args()
    if args.fingerprint:
        print(fingerprint())
        return 0
    failures = verify()
    if failures:
        print("NOT READY")
        for failure in failures:
            print("- " + failure)
        return 1
    print("READY — all R01–R18 have dated evidence for this source fingerprint.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
