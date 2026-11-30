#!/usr/bin/env python3
"""Replace all Pi-hole lists with configured local hosts files (Pi-hole v6)."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

from build import DOMAIN

ROOT = Path(__file__).resolve().parent
GROUP_NAME = 'Filtered'


def read_lists(config):
    lists = []
    seen = set()
    for line in config.read_text().splitlines():
        name = line.split('#', 1)[0].strip()
        if not name:
            continue
        path = (config.parent / name).resolve(strict=True)
        if path in seen:
            raise ValueError(f'Duplicate source: {path}')
        seen.add(path)
        domains = set()
        for number, entry in enumerate(path.read_text().splitlines(), 1):
            fields = entry.split('#', 1)[0].split()
            if not fields:
                continue
            if len(fields) != 2 or fields[0] != '0.0.0.0' or not DOMAIN.fullmatch(fields[1]):
                raise ValueError(f'{path}:{number}: expected 0.0.0.0 and a lowercase hostname')
            domains.add(fields[1])
        if not domains:
            raise ValueError(f'Empty source: {path}')
        lists.append((path.name, domains))
    if not lists:
        raise ValueError('Configuration must select at least one nonempty hosts file')
    return lists


def connect(path):
    # mode=rw prevents silently creating an empty database at a wrong path.
    db = sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=30)
    db.execute('PRAGMA foreign_keys=ON')
    return db


def filtered_group_id(db):
    row = db.execute('SELECT id, enabled FROM "group" WHERE name=?', (GROUP_NAME,)).fetchone()
    if row is None or row[1] != 1:
        raise ValueError('The Filtered group must exist and be enabled')
    return row[0]


def validate_database(db):
    required = {'adlist', 'adlist_by_group', 'domainlist', 'domainlist_by_group',
                'gravity', 'antigravity', 'group', 'client', 'client_by_group'}
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not required <= tables:
        raise ValueError('Expected a Pi-hole v6 gravity database; missing tables: ' +
                         ', '.join(sorted(required - tables)))
    filtered_group_id(db)
    if db.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
        raise ValueError('Database integrity check failed')


def replace_lists(db, sources):
    # Keep deletion and insertion atomic. Preserve schema, clients and groups.
    with db:
        db.execute('BEGIN IMMEDIATE')
        group_id = filtered_group_id(db)
        for table in ('gravity', 'antigravity', 'adlist_by_group',
                      'domainlist_by_group', 'adlist', 'domainlist'):
            db.execute(f'DELETE FROM {table}')
        for address, name in sources:
            cursor = db.execute(
                'INSERT INTO adlist (address, enabled, comment, type) VALUES (?, 1, ?, 0)',
                (address, f'Local rebuild: {name}'))
            # Remove any Default assignment created by Pi-hole's insert trigger.
            db.execute('DELETE FROM adlist_by_group WHERE adlist_id=?', (cursor.lastrowid,))
            db.execute('INSERT INTO adlist_by_group (adlist_id, group_id) VALUES (?, ?)',
                       (cursor.lastrowid, group_id))


def rebuild(config, apply):
    lists = read_lists(config)
    print('Replace ALL subscriptions and manual allow/deny rules with:', flush=True)
    for name, domains in lists:
        print(f'  {name}: {len(domains)} domains', flush=True)
    print('New lists apply to the Filtered group. Clients and groups are preserved.', flush=True)
    if not apply:
        print('Preview only. Run with --apply on the Pi-hole host to rebuild.')
        return
    if os.geteuid() != 0:
        raise ValueError('Run with sudo on the Pi-hole host')
    pihole = shutil.which('pihole')
    ftl = shutil.which('pihole-FTL')
    if not pihole or not ftl:
        raise ValueError('pihole and pihole-FTL must be installed and on PATH')
    # Ask FTL for the active path so custom gravity locations are respected.
    database = Path(subprocess.check_output(
        [ftl, '--config', 'files.gravity'], text=True).strip())
    if not database.is_absolute() or not database.is_file():
        raise ValueError(f'FTL did not return an existing absolute database path: {database}')
    with closing(connect(database)) as db:
        validate_database(db)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
        backup_dir = Path(tempfile.mkdtemp(prefix=f'list-backup-{stamp}-', dir=database.parent))
        backup = backup_dir / 'gravity.db'
        with closing(sqlite3.connect(backup)) as saved:
            db.backup(saved)
        print(f'Backup: {backup}', flush=True)
        # Immutable snapshots remain available for subsequent scheduled gravity runs.
        source_dir = Path(tempfile.mkdtemp(prefix='local-lists-', dir=database.parent))
        source_dir.chmod(0o755)
        sources = []
        for index, (name, domains) in enumerate(lists):
            target = source_dir / f'{index}.txt'
            target.write_text(''.join(f'0.0.0.0 {host}\n' for host in sorted(domains)))
            target.chmod(0o644)
            sources.append((target.as_uri(), name))
        replace_lists(db, sources)
    # Close the connection: gravity can replace the database file during rebuilding.
    try:
        subprocess.run([pihole, '-g', '-f'], check=True)
        with closing(connect(database)) as db:
            for (address, _), (_, expected) in zip(sources, lists):
                row = db.execute('SELECT id, status FROM adlist WHERE address=? AND type=0',
                                 (address,)).fetchone()
                if row is None or row[1] not in (1, 2):
                    raise ValueError(f'Gravity could not load {address}')
                actual = {r[0] for r in db.execute(
                    'SELECT domain FROM gravity WHERE adlist_id=?', (row[0],))}
                if actual != expected:
                    raise ValueError(f'Gravity content differs from configured hosts: {address}')
        subprocess.run([pihole, 'reloadlists'], check=True)
    except (subprocess.CalledProcessError, OSError, ValueError, sqlite3.Error):
        print(f'Rebuild failed after replacing lists. Original database backup: {backup}', flush=True)
        print('Fix the reported problem and rerun, or restore the backup with FTL stopped.', flush=True)
        raise
    print('Rebuild complete; verified all configured domains.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'rebuild-lists.txt')
    parser.add_argument('--apply', action='store_true', help='back up, clear all lists, and rebuild')
    args = parser.parse_args()
    try:
        rebuild(args.config.resolve(), args.apply)
    except (ValueError, OSError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Error: {error}\n')
