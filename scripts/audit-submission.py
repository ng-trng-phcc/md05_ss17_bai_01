#!/usr/bin/env python3
"""Local pre-publication audit. Does not print suspected secret contents."""
import hashlib
import pathlib
import re
import subprocess

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
screenshots = sorted((ROOT / "homework/session_17/exercise_01").glob("*.png"))
assert len(screenshots) == 12, f"Expected 12 evidence images; found {len(screenshots)}"
hashes = []
for path in screenshots:
    with Image.open(path) as image:
        assert image.format == "PNG"
        size = image.size
        image.verify()
    assert size[0] >= 1200 and size[1] >= 600
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    hashes.append(f"{digest}  {path.relative_to(ROOT)}")
    print(f"PNG decode PASS: {path.name} {size[0]}x{size[1]} SHA256={digest}")
manifest = ROOT / "docs/evidence/SHA256SUMS"
manifest.write_text("\n".join(hashes) + "\n")
patterns = [
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)authorization:\s*(?:bearer|basic)\s+[A-Za-z0-9+/=._-]{12,}"),
    re.compile(r"(?i)https?://[^\s/@:]+:[^\s/@]+@"),
]
issues = []
files = 0
for path in sorted(ROOT.rglob("*")):
    if not path.is_file() or any(part in {".git", ".runtime", "__pycache__"} for part in path.relative_to(ROOT).parts):
        continue
    relative = path.relative_to(ROOT)
    files += 1
    if path.stat().st_size > 10 * 1024 * 1024:
        issues.append(str(relative) + ": file larger than 10 MiB")
    if path.name == ".env" or path.suffix in {".key", ".pem", ".qcow2", ".vmdk", ".tar"}:
        issues.append(str(relative) + ": prohibited artifact")
    if path.suffix == ".png" or path == pathlib.Path(__file__).resolve():
        continue
    text = path.read_text()
    for number, pattern in enumerate(patterns, 1):
        if pattern.search(text):
            issues.append(f"{relative}: secret-shaped pattern #{number} (content suppressed)")
assert not issues, "\n".join(issues)
compose = (ROOT / "docker-compose.yml").read_text()
readme = (ROOT / "README.md").read_text()
block = readme.split("## 3. Compose đã sửa — đầy đủ", 1)[1].split("```yaml\n", 1)[1].split("```", 1)[0]
assert block == compose, "README complete Compose block differs from actual file"
for script in (ROOT / "scripts").glob("*.sh"):
    subprocess.run(["bash", "-n", str(script)], check=True)
for script in (ROOT / "scripts").glob("*.py"):
    compile(script.read_text(), str(script), "exec")
subprocess.run(["bash", "scripts/docker-lab.sh", "compose", "-p", "rikkei-ss17-bai01", "config", "-q"], cwd=ROOT, check=True)
assert 'ELASTICSEARCH_HOSTS: "http://elasticsearch:9200"' in compose
assert "ELASTICSEARCH_HOSTS=http://elasticsearch:9300" in (ROOT / "docs/legacy/docker-compose.yml").read_text()
assert "Overall verification: PASS" in (ROOT / "docs/evidence/13-final-live-verification.txt").read_text()
assert "All recorded assignment processes exited: PASS" in (ROOT / "docs/evidence/final-state.txt").read_text()
print(f"Sensitive-information / artifact audit: PASS ({files} files checked; no secret-shaped matches)")
print("Script syntax / README Compose consistency / Compose syntax / recorded live verification: PASS")
print("Screenshot visual review is separate: 12 images reviewed for correct content and no credentials.")
print("Optional regression helper: syntax checked only, not executed in submission session.")
