"""Create a source archive and hashes from verified local release artifacts."""

import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", ".release-work", ".recording", "__pycache__", ".pytest_cache",
            "runs", "build", "dist", "wheelhouse", "node_modules", "public", ".vercel", "local-scenarios"}


def main():
    release = json.loads((ROOT / "reports/release.json").read_text())
    if not release["passed"]:
        raise RuntimeError("Release verification must pass before packaging")
    for relative in ("docs/demo/agent-rehearsal-demo.mp4", "docs/screenshots/manifest.json", "LICENSE"):
        if not (ROOT / relative).is_file():
            raise RuntimeError(f"Missing release artifact: {relative}")
    members = [p for p in ROOT.rglob("*") if p.is_file()
               and not any(part in EXCLUDED or part.endswith(".egg-info") for part in p.relative_to(ROOT).parts)
               and p.suffix not in (".pyc", ".pyo")]
    for document in [p for p in members if p.suffix == ".md"]:
        for target in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            local = (document.parent / target.split("#", 1)[0]).resolve()
            if not local.exists():
                raise RuntimeError(f"Broken documentation link in {document.name}: {target}")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive = dist / "agent-rehearsal-0.1.1-source.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for member in sorted(members):
            bundle.write(member, Path("agent-rehearsal-0.1.1") / member.relative_to(ROOT))
    outputs = [archive, dist / "agent_rehearsal-0.1.1-py3-none-any.whl"]
    hashes = [f"{hashlib.sha256(output.read_bytes()).hexdigest()}  {output.name}" for output in outputs]
    (dist / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n")
    print(f"Packaged {len(members)} source files; all local documentation links resolve.")
    for output in outputs:
        print(f"{output.name}: {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
