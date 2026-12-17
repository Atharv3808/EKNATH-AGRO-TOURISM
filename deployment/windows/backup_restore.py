"""
Windows-compatible Backup & Restore utility for Eknath Agro Tourism.
Packages PostgreSQL dump (pg_dump), media/, and config/.env into a timestamped ZIP
under %PROGRAMDATA%\\EknathAgroTourism\\backups\\.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path


def get_data_dir() -> Path:
    env_dir = os.environ.get("EKNATH_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    if os.name == "nt":
        return Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "EknathAgroTourism"
    return Path.home() / ".eknath_agro_tourism"


def load_env_dict(env_path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    if not env_path.exists():
        return vals
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        vals[k.strip()] = v.strip()
    return vals


def find_pg_tool(tool_name: str) -> str:
    exe_name = f"{tool_name}.exe" if os.name == "nt" else tool_name
    found = shutil.which(exe_name)
    if found:
        return found
    if os.name == "nt":
        pg_root = Path(r"C:\Program Files\PostgreSQL")
        if pg_root.exists():
            for ver_dir in sorted(pg_root.iterdir(), reverse=True):
                cand = ver_dir / "bin" / exe_name
                if cand.exists():
                    return str(cand)
    raise FileNotFoundError(f"Could not locate {exe_name} on PATH or in C:\\Program Files\\PostgreSQL.")


def run_backup(retention_days: int = 30) -> Path:
    data_dir = get_data_dir()
    backups_dir = data_dir / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    env_cfg = load_env_dict(data_dir / "config" / ".env")

    db_name = env_cfg.get("POSTGRES_DB", os.environ.get("POSTGRES_DB", "eknath_agro"))
    db_user = env_cfg.get("POSTGRES_USER", os.environ.get("POSTGRES_USER", "eknath_user"))
    db_host = env_cfg.get("POSTGRES_HOST", os.environ.get("POSTGRES_HOST", "127.0.0.1"))
    db_port = env_cfg.get("POSTGRES_PORT", os.environ.get("POSTGRES_PORT", "5432"))
    db_pass = env_cfg.get("POSTGRES_PASSWORD", os.environ.get("POSTGRES_PASSWORD", ""))

    pg_dump = find_pg_tool("pg_dump")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = backups_dir / f"eknath_backup_{ts}.zip"

    proc_env = os.environ.copy()
    if db_pass:
        proc_env["PGPASSWORD"] = db_pass

    with tempfile.TemporaryDirectory() as tmp:
        dump_file = Path(tmp) / f"{db_name}.dump"
        subprocess.run(
            [
                pg_dump,
                "-h", db_host,
                "-p", db_port,
                "-U", db_user,
                "-F", "c",
                "-f", str(dump_file),
                db_name,
            ],
            env=proc_env,
            check=True,
        )

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(dump_file, arcname=f"database/{db_name}.dump")
            media_dir = data_dir / "media"
            if media_dir.exists():
                for f in media_dir.rglob("*"):
                    if f.is_file():
                        zf.write(f, arcname=str(Path("media") / f.relative_to(media_dir)))
            cfg_file = data_dir / "config" / ".env"
            if cfg_file.exists():
                zf.write(cfg_file, arcname="config/.env")

        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Backup archive integrity check failed on {bad}")

    # Apply retention policy
    cutoff = datetime.now().timestamp() - (retention_days * 86400)
    for old in backups_dir.glob("eknath_backup_*.zip"):
        if old.stat().st_mtime < cutoff:
            old.unlink(missing_ok=True)

    print(f"Backup completed and verified: {zip_path}")
    return zip_path


def run_restore(zip_file: Path, confirmed: bool) -> None:
    if not confirmed:
        print("ERROR: Restore requires --confirm to overwrite existing database & media.", file=sys.stderr)
        sys.exit(2)
    if not zip_file.exists():
        raise FileNotFoundError(f"Backup file not found: {zip_file}")

    data_dir = get_data_dir()
    env_cfg = load_env_dict(data_dir / "config" / ".env")
    db_name = env_cfg.get("POSTGRES_DB", os.environ.get("POSTGRES_DB", "eknath_agro"))
    db_user = env_cfg.get("POSTGRES_USER", os.environ.get("POSTGRES_USER", "eknath_user"))
    db_host = env_cfg.get("POSTGRES_HOST", os.environ.get("POSTGRES_HOST", "127.0.0.1"))
    db_port = env_cfg.get("POSTGRES_PORT", os.environ.get("POSTGRES_PORT", "5432"))
    db_pass = env_cfg.get("POSTGRES_PASSWORD", os.environ.get("POSTGRES_PASSWORD", ""))

    pg_restore = find_pg_tool("pg_restore")
    proc_env = os.environ.copy()
    if db_pass:
        proc_env["PGPASSWORD"] = db_pass

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(zip_file, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Corrupted backup archive: {bad}")
            zf.extractall(tmp_dir)

        dump_candidates = list((tmp_dir / "database").glob("*.dump"))
        if not dump_candidates:
            raise RuntimeError("No .dump file found inside backup archive.")

        subprocess.run(
            [
                pg_restore,
                "-h", db_host,
                "-p", db_port,
                "-U", db_user,
                "-d", db_name,
                "--clean",
                "--if-exists",
                str(dump_candidates[0]),
            ],
            env=proc_env,
            check=True,
        )

        extracted_media = tmp_dir / "media"
        if extracted_media.exists():
            target_media = data_dir / "media"
            target_media.mkdir(parents=True, exist_ok=True)
            for src in extracted_media.rglob("*"):
                if src.is_file():
                    dest = target_media / src.relative_to(extracted_media)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)

    print(f"Restore completed successfully from {zip_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Eknath Agro Tourism Backup & Restore")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--retention-days", type=int, default=30)
    r = sub.add_parser("restore")
    r.add_argument("--file", required=True, type=Path)
    r.add_argument("--confirm", action="store_true")

    args = parser.parse_args()
    if args.command == "backup":
        run_backup(args.retention_days)
    elif args.command == "restore":
        run_restore(args.file, args.confirm)
