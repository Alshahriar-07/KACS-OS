#!/usr/bin/env python3
"""KACS OS repository validation (Python standard library only).

Checks the STEP 01 repository baseline:
1. Required canonical root context files.
2. The 16 product decisions and the ADR register.
3. Markdown relative links in active documents.
4. Asset existence and complete asset-manifest documentation.
5. Asset hashes, sizes, formats, and dimensions against the fixture manifest.
6. ADR ID consistency.
7. Requirement ID consistency.
8. Duplicate active documentation warnings.
9. Missing or broken references (asset paths, docs, OQ IDs, mark.png, legacy casing).

PLAN/ is a frozen historical archive and is excluded from active-document checks.
Run: python scripts/validate_repo.py
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_CONTEXT_FILES = (
    "README.md",
    "PROJECT_BRAIN.md",
    "PROJECT_STATUS.md",
    "IMPORTANT_DECISIONS.md",
    "OPEN_QUESTIONS.md",
    "AI_AGENT_WORK_PROTOCOL.md",
    "TRACE.md",
    "CHANGELOG.md",
)

# Canonical root docs that must not have an editable duplicate under PROJECT DOCS/.
CANONICAL_DUPLICATE_NAMES = (
    "PROJECT_BRAIN.md",
    "PROJECT_STATUS.md",
    "IMPORTANT_DECISIONS.md",
    "OPEN_QUESTIONS.md",
    "AI_AGENT_WORK_PROTOCOL.md",
    "TRACE.md",
    "CHANGELOG.md",
)

PRODUCT_ADRS = tuple(f"ADR-{n:03d}" for n in range(1, 17))
GOVERNANCE_ADRS = tuple(f"ADR-{n:03d}" for n in range(17, 21))
ALL_ADRS = PRODUCT_ADRS + GOVERNANCE_ADRS
ALL_ADR_SET = set(ALL_ADRS)

# KOS-001..KOS-014 come from the legacy feature matrix. KOS-015 preserves the
# old TRACE row "Research project workflow" without reusing a conflicting ID.
REQUIRED_KOS_IDS = tuple(f"KOS-{n:03d}" for n in range(1, 16))
REQUIRED_KOS_SET = set(REQUIRED_KOS_IDS)

POINTER_MARKER = "CANONICAL-POINTER"

REQUIRED_ASSET_FIELDS = (
    "path",
    "format",
    "width",
    "height",
    "size_bytes",
    "sha256",
    "intended_usage",
    "validation_status",
)

LINK_RE = re.compile(
    r"\[[^\]]*\]\(\s*(<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"]*\")?\s*\)"
)
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _rel(path: Path, repo: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _active_markdown(repo: Path) -> list[Path]:
    paths: list[Path] = []
    paths.extend(sorted(repo.glob("*.md")))
    docs = repo / "PROJECT DOCS"
    if docs.is_dir():
        paths.extend(sorted(docs.rglob("*.md")))
    seen: set[Path] = set()
    result: list[Path] = []
    for p in paths:
        rp = p.resolve()
        if rp not in seen and p.is_file():
            seen.add(rp)
            result.append(p)
    return result


def _strip_fenced_blocks(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"~~~.*?~~~", "", text, flags=re.S)
    return text


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sniff_format(path: Path) -> str:
    head = path.read_bytes()[:16]
    if head[:2] == b"\xff\xd8":
        return "JPEG"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if head[:4] == b"\x00\x00\x01\x00":
        return "ICO"
    if head[:2] == b"BM":
        return "BMP"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    if head[:3] == b"GIF":
        return "GIF"
    return "UNKNOWN"


def _jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9):
            continue
        if i + 2 > len(data):
            break
        length = struct.unpack(">H", data[i : i + 2])[0]
        if marker in (
            0xC0,
            0xC1,
            0xC2,
            0xC3,
            0xC5,
            0xC6,
            0xC7,
            0xC9,
            0xCA,
            0xCB,
            0xCD,
            0xCE,
            0xCF,
        ):
            height, width = struct.unpack(">HH", data[i + 3 : i + 7])
            return width, height
        i += length
    return None


def _image_dimensions(path: Path, fmt: str) -> tuple[int, int] | None:
    data = path.read_bytes()
    if fmt == "PNG":
        if len(data) < 24:
            return None
        return struct.unpack(">II", data[16:24])
    if fmt == "JPEG":
        return _jpeg_dimensions(data)
    if fmt == "ICO":
        if len(data) < 22:
            return None
        count = struct.unpack("<H", data[4:6])[0]
        if count < 1:
            return None
        width, height = data[6], data[7]
        return (width or 256), (height or 256)
    return None


def _load_asset_manifest(repo: Path):
    manifest_path = repo / "tests" / "fixtures" / "asset_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return manifest, manifest_path


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def check_required_context_files(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    for name in REQUIRED_CONTEXT_FILES:
        path = repo / name
        if not path.is_file():
            errors.append(f"missing required canonical file: {name}")
        elif path.stat().st_size == 0:
            errors.append(f"required canonical file is empty: {name}")
    notes.append(f"{len(REQUIRED_CONTEXT_FILES)} canonical root files checked")
    return errors, warnings, notes


def _table_ids(text: str, prefix: str) -> list[str]:
    ids: list[str] = []
    pattern = re.compile(rf"^\|\s*({prefix}-\d{{3}})\s*\|", re.M)
    for match in pattern.finditer(text):
        ids.append(match.group(1))
    return ids


def check_product_decisions(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    imp_path = repo / "IMPORTANT_DECISIONS.md"
    log_path = repo / "PROJECT DOCS" / "17_PROJECT_TRACKING" / "DECISION_LOG.md"
    if not imp_path.is_file():
        errors.append("missing IMPORTANT_DECISIONS.md")
    if not log_path.is_file():
        errors.append("missing DECISION_LOG.md")
    if errors:
        return errors, warnings, notes

    imp_text = _read_text(imp_path)
    imp_ids = _table_ids(imp_text, "ADR")
    if len(imp_ids) != len(set(imp_ids)):
        errors.append("duplicate ADR rows in IMPORTANT_DECISIONS.md")
    for aid in ALL_ADRS:
        if aid not in imp_ids:
            errors.append(f"IMPORTANT_DECISIONS.md missing {aid}")
    for line in imp_text.splitlines():
        match = re.match(r"^\|\s*(ADR-\d{3})\s*\|([^|]*)\|([^|]*)\|", line)
        if not match:
            continue
        aid = match.group(1)
        if aid not in ALL_ADR_SET:
            continue
        decision = match.group(2).strip()
        status = match.group(3).strip()
        if not decision:
            errors.append(f"IMPORTANT_DECISIONS.md has empty decision text for {aid}")
        if "Accepted" not in status and "Review" not in status:
            errors.append(f"IMPORTANT_DECISIONS.md has unexpected status for {aid}: {status!r}")

    log_text = _read_text(log_path)
    headings = re.findall(r"^##\s+(ADR-\d{3})\b", log_text, flags=re.M)
    if len(headings) != len(set(headings)):
        errors.append("duplicate ADR headings in DECISION_LOG.md")
    for aid in ALL_ADRS:
        if aid not in headings:
            errors.append(f"DECISION_LOG.md missing {aid}")
    for aid in headings:
        if aid not in ALL_ADR_SET:
            errors.append(f"DECISION_LOG.md has unexpected ADR heading: {aid}")
    sections = re.split(r"^##\s+", log_text, flags=re.M)
    for section in sections:
        match = re.match(r"(ADR-\d{3})\b", section)
        if match and match.group(1) in ALL_ADR_SET:
            if "**Decision:**" not in section:
                errors.append(f"DECISION_LOG.md {match.group(1)} has no Decision field")
            if "**Status:**" not in section:
                errors.append(f"DECISION_LOG.md {match.group(1)} has no Status field")
    if "Legacy ADR numbering migration" not in log_text:
        errors.append("DECISION_LOG.md missing legacy ADR migration mapping")

    notes.append(
        f"{len(PRODUCT_ADRS)} product decisions and {len(GOVERNANCE_ADRS)} governance decisions present"
    )
    return errors, warnings, notes


def check_markdown_links(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    count = 0
    for path in _active_markdown(repo):
        text = _strip_fenced_blocks(_read_text(path))
        text = re.sub(r"`[^`\n]*`", "", text)
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1].strip()
            if not target or target.startswith("#"):
                continue
            if SCHEME_RE.match(target) or target.startswith("//"):
                continue
            target = target.split("#", 1)[0]
            target = unquote(target).strip()
            if not target:
                continue
            count += 1
            if target.startswith("/"):
                candidate = (repo / target.lstrip("/")).resolve()
            else:
                candidate = (path.parent / target).resolve()
            try:
                candidate.relative_to(repo.resolve())
            except ValueError:
                errors.append(f"{_rel(path, repo)}: link escapes repository: {target}")
                continue
            if not candidate.exists():
                errors.append(f"{_rel(path, repo)}: broken link: {target}")
    notes.append(f"{count} relative Markdown links checked in active documents")
    return errors, warnings, notes


def check_asset_existence(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    try:
        manifest, manifest_path = _load_asset_manifest(repo)
    except FileNotFoundError:
        return ["missing tests/fixtures/asset_manifest.json"], warnings, notes
    except json.JSONDecodeError as exc:
        return [f"invalid tests/fixtures/asset_manifest.json: {exc}"], warnings, notes

    entries = manifest.get("assets", [])
    if not isinstance(entries, list) or not entries:
        return ["asset manifest has no assets list"], warnings, notes

    paths: list[str] = []
    for entry in entries:
        missing_fields = [
            field
            for field in REQUIRED_ASSET_FIELDS
            if field not in entry or entry[field] in (None, "")
        ]
        if missing_fields:
            errors.append(
                f"asset manifest entry missing fields {missing_fields}: "
                f"{entry.get('path', '<unknown>')}"
            )
        path = entry.get("path", "")
        if not isinstance(path, str) or not path.startswith("Assest/"):
            errors.append(f"asset manifest path is not under Assest/: {path!r}")
        paths.append(path)

    if len(paths) != len(set(paths)):
        errors.append("duplicate asset paths in asset manifest")

    asset_root = repo / "Assest"
    actual: set[str] = set()
    if not asset_root.is_dir():
        errors.append("missing Assest/ directory")
    else:
        for item in asset_root.rglob("*"):
            if item.is_file():
                actual.add(item.relative_to(repo).as_posix())

    declared = set(paths)
    for path in sorted(declared - actual):
        errors.append(f"manifest asset missing from disk: {path}")
    for path in sorted(actual - declared):
        errors.append(f"undocumented asset file on disk: {path}")

    manifest_md = repo / "PROJECT DOCS" / "04_DESIGN" / "ASSET_MANIFEST.md"
    if not manifest_md.is_file():
        errors.append("missing PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md")
    else:
        md_text = _read_text(manifest_md)
        for entry in entries:
            path = entry.get("path")
            sha = entry.get("sha256")
            if path and path not in md_text:
                errors.append(f"ASSET_MANIFEST.md does not document {path}")
            if sha and sha not in md_text:
                errors.append(f"ASSET_MANIFEST.md does not record SHA-256 for {path}")
        for token in re.findall(r"`(Assest/[^`\n]+)`", md_text):
            tok = token.strip()
            if any(ch in tok for ch in "*{<…"):
                continue
            if not (repo / tok.rstrip(".,;:")).exists():
                errors.append(f"ASSET_MANIFEST.md references nonexistent asset: {token}")

    if len(entries) == 11:
        notes.append(f"manifest documents {len(entries)} asset files")
    else:
        expected = manifest.get("step01_brief_expected_count", 11)
        notes.append(
            f"manifest documents {len(entries)} actual asset files; "
            f"STEP 01 brief expected {expected}. Discrepancy is tracked in OQ-022."
        )
    return errors, warnings, notes


def check_asset_hashes(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    try:
        manifest, _ = _load_asset_manifest(repo)
    except FileNotFoundError:
        return ["missing tests/fixtures/asset_manifest.json"], warnings, notes
    except json.JSONDecodeError as exc:
        return [f"invalid tests/fixtures/asset_manifest.json: {exc}"], warnings, notes

    checked = 0
    for entry in manifest.get("assets", []):
        path_str = entry.get("path", "")
        path = repo / path_str
        if not path.is_file():
            errors.append(f"cannot hash missing asset: {path_str}")
            continue
        checked += 1
        actual_sha = _sha256_file(path)
        expected_sha = str(entry.get("sha256", "")).lower()
        if actual_sha != expected_sha:
            errors.append(
                f"asset SHA-256 mismatch for {path_str}: expected {expected_sha}, got {actual_sha}"
            )
        actual_size = path.stat().st_size
        if actual_size != entry.get("size_bytes"):
            errors.append(
                f"asset size mismatch for {path_str}: expected {entry.get('size_bytes')}, got {actual_size}"
            )
        actual_fmt = _sniff_format(path)
        expected_fmt = str(entry.get("format", "")).upper()
        if actual_fmt != expected_fmt:
            errors.append(
                f"asset format mismatch for {path_str}: expected {expected_fmt}, got {actual_fmt}"
            )
            continue
        dims = _image_dimensions(path, actual_fmt)
        expected_dims = (entry.get("width"), entry.get("height"))
        if dims is None:
            errors.append(f"could not read dimensions for {path_str}")
        elif dims != expected_dims:
            errors.append(
                f"asset dimensions mismatch for {path_str}: expected {expected_dims[0]}x{expected_dims[1]}, "
                f"got {dims[0]}x{dims[1]}"
            )
    notes.append(f"{checked} asset hashes, sizes, formats, and dimensions verified")
    return errors, warnings, notes


def check_adr_consistency(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    for path in _active_markdown(repo):
        text = _strip_fenced_blocks(_read_text(path))
        for match in re.finditer(r"\bADR-(\d+)\b", text):
            token = match.group(0)
            if token not in ALL_ADR_SET:
                errors.append(f"{_rel(path, repo)}: unknown ADR reference {token}")
    notes.append("ADR references in active documents resolve to ADR-001..ADR-020")
    return errors, warnings, notes


def check_requirement_consistency(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    trace = repo / "TRACE.md"
    if not trace.is_file():
        return ["missing root TRACE.md"], warnings, notes
    text = _read_text(trace)
    ids: list[str] = []
    spec_tokens: set[str] = set()
    for line in text.splitlines():
        match = re.match(r"^\|\s*(KOS-\d{3})\s*\|", line)
        if not match:
            continue
        ids.append(match.group(1))
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 3:
            for token in re.findall(r"`([^`\n]+)`", cells[2]):
                if token.startswith("PROJECT DOCS/"):
                    spec_tokens.add(token)
    if len(ids) != len(set(ids)):
        errors.append("duplicate requirement IDs in TRACE.md")
    for kid in REQUIRED_KOS_IDS:
        if kid not in ids:
            errors.append(f"TRACE.md missing requirement {kid}")
    for kid in ids:
        if kid not in REQUIRED_KOS_SET:
            errors.append(f"TRACE.md has unexpected requirement ID {kid}")
    for token in sorted(spec_tokens):
        if not (repo / token).exists():
            errors.append(f"TRACE.md references missing specification: {token}")
    if "Legacy requirement ID migration" not in text:
        errors.append("TRACE.md missing legacy requirement ID migration mapping")
    notes.append(f"{len(ids)} requirement IDs traced (KOS-001..KOS-015)")
    return errors, warnings, notes


def check_duplicate_documentation(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    content_hashes: dict[str, list[Path]] = {}
    pointer_count = 0
    for path in _active_markdown(repo):
        text = _read_text(path)
        if POINTER_MARKER in text:
            pointer_count += 1
            continue
        digest = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()
        content_hashes.setdefault(digest, []).append(path)
    for group in content_hashes.values():
        if len(group) > 1:
            names = ", ".join(_rel(p, repo) for p in group)
            warnings.append(f"duplicate active document content: {names}")

    docs = repo / "PROJECT DOCS"
    if docs.is_dir():
        for path in sorted(docs.rglob("*.md")):
            if path.name in CANONICAL_DUPLICATE_NAMES:
                if POINTER_MARKER not in _read_text(path):
                    errors.append(
                        "editable duplicate of canonical root document: "
                        f"{_rel(path, repo)}"
                    )
    notes.append(f"{pointer_count} compatibility pointer files found under active docs")
    return errors, warnings, notes


def check_missing_or_broken_references(repo: Path):
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []

    readme = repo / "README.md"
    if readme.is_file():
        readme_text = _read_text(readme)
        for name in REQUIRED_CONTEXT_FILES:
            if name == "README.md":
                continue
            if name not in readme_text:
                errors.append(f"README.md does not reference canonical document {name}")

    defined_oqs: set[str] = set()
    oq_path = repo / "OPEN_QUESTIONS.md"
    if oq_path.is_file():
        for line in _read_text(oq_path).splitlines():
            match = re.match(r"^\|\s*(OQ-\d{3})\s*\|", line)
            if match:
                defined_oqs.add(match.group(1))
    if not defined_oqs:
        errors.append("no OQ-### entries found in OPEN_QUESTIONS.md")

    for path in _active_markdown(repo):
        text = _read_text(path)
        rel = _rel(path, repo)
        stripped = _strip_fenced_blocks(text)
        for token in sorted(set(re.findall(r"\bOQ-\d{3}\b", stripped))):
            if token not in defined_oqs:
                errors.append(f"{rel}: references undefined open question {token}")
        for token in re.findall(r"`(Assest/[^`\n]+)`", stripped):
            tok = token.strip()
            if any(ch in tok for ch in "*{<…"):
                continue
            tok = tok.rstrip(".,;:")
            if not (repo / tok).exists():
                errors.append(f"{rel}: references missing asset path {token}")
        for token in re.findall(r"`(PROJECT DOCS/[^`\n]+)`", stripped):
            tok = token.strip().rstrip(".,;:")
            if any(ch in tok for ch in "*{<…"):
                continue
            if tok.endswith("/") or tok.endswith(".md"):
                if not (repo / tok).exists():
                    errors.append(f"{rel}: references missing documentation path {token}")
        for lineno, line in enumerate(text.splitlines(), start=1):
            lowered = line.lower()
            if "mark.png" in line:
                exempt = any(
                    word in lowered
                    for word in ("missing", "does not exist", "not present", "oq-019", "legacy", "historical")
                )
                if not exempt:
                    errors.append(
                        f"{rel}:{lineno}: reference to nonexistent asset mark.png"
                    )
            if re.search(r"\bassest/", line):
                exempt = any(
                    word in lowered for word in ("legacy", "historical", "oq-019", "plan/")
                )
                if not exempt:
                    warnings.append(
                        f"{rel}:{lineno}: lowercase 'assest/' path; active docs must use 'Assest/'"
                    )

    notes.append(
        f"{len(defined_oqs)} OQ IDs defined; asset/doc references and mark.png checked"
    )
    return errors, warnings, notes


CHECKS = (
    (1, "Required context files", check_required_context_files),
    (2, "Sixteen product decisions and ADR register", check_product_decisions),
    (3, "Markdown relative links", check_markdown_links),
    (4, "Asset existence and manifest documentation", check_asset_existence),
    (5, "Asset hashes, sizes, formats, and dimensions", check_asset_hashes),
    (6, "ADR ID consistency", check_adr_consistency),
    (7, "Requirement ID consistency", check_requirement_consistency),
    (8, "Duplicate documentation warnings", check_duplicate_documentation),
    (9, "Missing or broken references", check_missing_or_broken_references),
)


def run_validation(repo: Path | None = None) -> dict:
    repo = Path(repo or ROOT).resolve()
    checks = []
    for number, name, func in CHECKS:
        try:
            errors, warnings, notes = func(repo)
        except Exception as exc:  # Defensive: a broken check is a failure.
            errors = [f"check raised {type(exc).__name__}: {exc}"]
            warnings = []
            notes = []
        if errors:
            status = "FAIL"
        elif warnings:
            status = "WARN"
        else:
            status = "PASS"
        checks.append(
            {
                "id": number,
                "name": name,
                "status": status,
                "errors": errors,
                "warnings": warnings,
                "notes": notes,
            }
        )
    total_errors = sum(len(check["errors"]) for check in checks)
    total_warnings = sum(len(check["warnings"]) for check in checks)
    return {
        "root": str(repo),
        "checks": checks,
        "errors": total_errors,
        "warnings": total_warnings,
        "passed": total_errors == 0,
    }


def print_report(result: dict) -> None:
    print("KACS OS repository validation")
    print(f"Root: {result['root']}")
    print()
    for check in result["checks"]:
        print(f"[{check['id']}] {check['name']}: {check['status']}")
        for note in check["notes"]:
            print(f"    INFO: {note}")
        for warning in check["warnings"]:
            print(f"    WARN: {warning}")
        for error in check["errors"]:
            print(f"    FAIL: {error}")
    print()
    print(
        f"RESULT: {len(result['checks'])} checks, "
        f"{result['errors']} failures, {result['warnings']} warnings"
    )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    result = run_validation()
    print_report(result)
    return 0 if result["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
