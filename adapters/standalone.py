"""Language packs distributed as upstream standalone binaries."""
import asyncio
import hashlib
import platform
import sys


# Release digests from JetBrains and the Expert GitHub release assets.
# Archive paths follow the server release, not a VS Code extension version.
def artifact(item, system=sys.platform, machine=None):
    arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "amd64"}.get(machine or platform.machine())
    key = f"{system}_{arch}"
    digest = item["sha256"].get(key)
    if not digest:
        raise ValueError("Use Linux or macOS on x64 or arm64")
    release = item["version"]
    if item["source"] == "expert":
        return f"https://github.com/expert-lsp/expert/releases/download/v{release}/expert_{key}", digest
    suffix = "-aarch64" if arch == "arm64" else ""
    ext = "sit" if system == "darwin" else "tar.gz"
    base = "https://download.jetbrains.com/language-server/kotlin-server"
    return f"{base}/{release}/kotlin-server-{release}{suffix}.{ext}", digest


def checksum(target):
    digest = hashlib.sha256()
    with target.open("rb") as f:
        while chunk := f.read(256 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


async def install_binary(job, stage, item, run):
    url, digest = artifact(item)
    target = stage / "download"
    await run(job, ["curl", "-q", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
                    "--proto", "=https", "--output", str(target), url], stage)
    if await asyncio.to_thread(checksum, target) != digest:
        raise ValueError("Language server checksum mismatch / previous installation kept")
    if item["source"] == "expert":
        target.chmod(0o755)
        target.rename(stage / "expert")
        return
    # JetBrains .sit files are ZIP bundles. ditto preserves the macOS runtime.
    if sys.platform == "darwin":
        await run(job, ["/usr/bin/ditto", "-x", "-k", str(target), str(stage)], stage)
    else:
        await run(job, ["tar", "-xzf", str(target)], stage)
    target.unlink()
    (stage / f"kotlin-server-{item['version']}").rename(stage / "kotlin-server")
