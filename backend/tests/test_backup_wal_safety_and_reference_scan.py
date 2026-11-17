import os
import sqlite3
import pytest
from pathlib import Path

def test_backup_wal_safety_and_reference_scan():
    repo_root = Path(__file__).resolve().parent.parent.parent
    backup_root = repo_root / "_archive_backup"
    
    assert backup_root.exists(), "Backup directory _archive_backup does not exist"
    
    backup_dirs = sorted(backup_root.glob("pre_phase1_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert len(backup_dirs) > 0, "No pre_phase1 backup folder found"
    
    latest_backup = backup_dirs[0]
    
    # 1. Verify git_status.txt, unstaged.patch, staged.patch, and untracked_snapshot
    assert (latest_backup / "git_status.txt").exists(), "git_status.txt missing in backup"
    assert (latest_backup / "unstaged.patch").exists(), "unstaged.patch missing in backup"
    assert (latest_backup / "staged.patch").exists(), "staged.patch missing in backup"
    assert (latest_backup / "untracked_snapshot").exists(), "untracked_snapshot missing in backup"
    
    # 2. Verify WAL-safe SQLite backup of chats.db
    backup_db = latest_backup / "backend_snapshot" / "chats.db"
    assert backup_db.exists(), "Backed up chats.db does not exist"
    
    conn = sqlite3.connect(backup_db)
    c = conn.cursor()
    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    assert integrity == "ok", f"Integrity check failed on backup chats.db: {integrity}"
    
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "chats" in tables, "chats table missing in backup chats.db"
    assert "messages" in tables, "messages table missing in backup chats.db"
    
    chats_count = c.execute("SELECT count(*) FROM chats").fetchone()[0]
    msgs_count = c.execute("SELECT count(*) FROM messages").fetchone()[0]
    assert chats_count > 0, "Backed up chats table is unexpectedly empty"
    assert msgs_count > 0, "Backed up messages table is unexpectedly empty"
    conn.close()
    
    # 3. Verify orphan reference scan report exists and orphaned files were safely moved
    scan_report = latest_backup / "orphan_reference_scan.txt"
    assert scan_report.exists(), "orphan_reference_scan.txt missing in backup"
    
    orphans_dir = latest_backup / "orphaned_files"
    assert orphans_dir.exists(), "orphaned_files directory missing in backup"
    
    archived_items = [p.name for p in orphans_dir.iterdir()]
    assert "mahabharata.index" in archived_items, "mahabharata.index not in archived_files"
    assert "mahabharata_meta.pkl" in archived_items, "mahabharata_meta.pkl not in archived_files"
    assert "itihasa_hf" in archived_items, "itihasa_hf not in archived_files"
    
    # 4. Assert root mahabharata.index no longer exists in root (only in backend/)
    assert not (repo_root / "mahabharata.index").exists(), "Root mahabharata.index was not moved"
    assert not (repo_root / "mahabharata_meta.pkl").exists(), "Root mahabharata_meta.pkl was not moved"
    assert not (repo_root / "itihasa_hf").exists(), "itihasa_hf was not moved from root"

