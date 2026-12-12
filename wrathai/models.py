# SPDX-License-Identifier: GPL-2.0-or-later
"""Model registry, integrity verification and explicit, verified installation."""
import hashlib
import json
import os
import re
import shutil
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

MANIFEST = Path(__file__).with_name("models.json")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class IntegrityError(Exception):
    pass


@dataclass
class Model:
    id: str
    name: str
    family: str
    params_b: float
    quant: str
    file: str
    url: str
    sha256: str
    license: str
    license_source: str
    roles: list = field(default_factory=list)
    size_bytes: int = None
    ctx_default: int = 4096
    min_ram_mb: int = 2048
    min_ram_note: str = ""
    thinking: bool = False


def home():
    return Path(os.environ.get("WRATHAI_HOME") or (Path.home() / ".local" / "share" / "wrathai"))


def models_dir():
    return home() / "models"


def load_manifest(path=MANIFEST):
    data = json.loads(Path(path).read_text())
    out = []
    for m in data["models"]:
        if not _HEX64.match(m.get("sha256", "")):
            raise ValueError(f"model {m.get('id')}: sha256 must be pinned (64 lowercase hex); unpinned models are refused")
        if not m.get("license") or not m.get("license_source"):
            raise ValueError(f"model {m['id']}: license and license_source are required")
        if not m["url"].startswith("https://"):
            raise ValueError(f"model {m['id']}: only https:// download URLs are allowed")
        if "/" in m["file"] or m["file"].startswith("."):
            raise ValueError(f"model {m['id']}: bad file name")
        out.append(Model(**{k: v for k, v in m.items() if k in Model.__dataclass_fields__}))
    return out


def get(model_id, path=MANIFEST):
    for m in load_manifest(path):
        if m.id == model_id:
            return m
    raise KeyError(f"unknown model id '{model_id}'; try: python3 -m wrathai models list")


def path_of(model, directory=None):
    return Path(directory or models_dir()) / model.file


def sha256_file(path, progress=None):
    h = hashlib.sha256()
    total = os.path.getsize(path)
    done = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
            done += len(b)
            if progress:
                progress(done, total)
    return h.hexdigest()


def verify(model, directory=None, progress=None):
    """True only if the file exists and its SHA-256 equals the pinned hash. A sidecar remembers a successful
    check keyed by (size, mtime) so a 1+ GB model is not re-hashed on every start; any change re-hashes."""
    p = path_of(model, directory)
    if not p.is_file():
        return False
    st = p.stat()
    side = p.with_name(p.name + ".verified.json")
    try:
        s = json.loads(side.read_text())
        if s == {"sha256": model.sha256, "size": st.st_size, "mtime_ns": st.st_mtime_ns}:
            return True
    except (OSError, ValueError):
        pass
    if sha256_file(p, progress) != model.sha256:
        return False
    try:
        side.write_text(json.dumps({"sha256": model.sha256, "size": st.st_size, "mtime_ns": st.st_mtime_ns}))
    except OSError:
        pass
    return True


def compat_issues(model, mem_available_mb, arch):
    issues = []
    if arch not in ("aarch64", "arm64", "x86_64", "amd64"):
        issues.append(f"architecture {arch} is untested")
    if mem_available_mb is not None and mem_available_mb < model.min_ram_mb:
        issues.append(f"needs about {model.min_ram_mb} MB RAM ({model.min_ram_note or 'estimate'}), only {mem_available_mb} MB available")
    return issues


def install(model, directory=None, progress=None, opener=urllib.request.urlopen):
    """Download to <file>.part while hashing, compare with the pinned hash, then rename. Nothing is kept on mismatch."""
    d = Path(directory or models_dir())
    d.mkdir(parents=True, exist_ok=True)
    need = int((model.size_bytes or 2 * 1024**3) * 1.05)
    if shutil.disk_usage(d).free < need:
        raise OSError(f"not enough free disk space in {d} (need about {need // 1024**2} MB)")
    dest = d / model.file
    part = d / (model.file + ".part")
    h = hashlib.sha256()
    done = 0
    with opener(urllib.request.Request(model.url, headers={"User-Agent": "wrathai/0.1"}), timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            h.update(b)
            done += len(b)
            if progress:
                progress(done, total)
    if h.hexdigest() != model.sha256:
        part.unlink(missing_ok=True)
        raise IntegrityError(f"SHA-256 mismatch for {model.file}: expected {model.sha256}, got {h.hexdigest()} (download discarded)")
    os.replace(part, dest)
    return dest
