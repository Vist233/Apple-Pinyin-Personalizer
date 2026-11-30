"""Add-only text replacement deployment, with explicit cloud-sync consent."""

import platform
import sqlite3
import subprocess
import time
from pathlib import Path

from .native import resource
from .storage import read_json, write_json

DATABASE = Path.home() / 'Library/KeyboardServices/TextReplacements.db'


def entries(database=None):
    with sqlite3.connect(f'file:{database or DATABASE}?mode=ro', uri=True) as connection:
        return set(connection.execute('SELECT ZUNIQUENAME,ZSHORTCUT,ZPHRASE '
                                      'FROM ZTEXTREPLACEMENTENTRY WHERE coalesce(ZWASDELETED,0)=0'))


def backup(destination):
    with sqlite3.connect(f'file:{DATABASE}?mode=ro', uri=True) as source:
        with sqlite3.connect(destination) as target:
            source.backup(target)
            if target.execute('pragma integrity_check').fetchone()[0] != 'ok':
                raise RuntimeError('Replacement backup failed integrity check')


def deploy_replacements(work, allow_cloud_sync):
    if not allow_cloud_sync:
        raise ValueError('This store can sync private text to iCloud; explicit consent is required')
    if platform.mac_ver()[0] != '27.2':
        raise RuntimeError('Replacement deployment is tested only on macOS 27.2')
    ledger = work / 'replacement-deployment.json'
    if ledger.exists():
        raise FileExistsError('Inspect the previous deployment; do not overwrite its receipt')
    backup_path = work / 'replacements-before.db'
    if backup_path.exists():
        raise FileExistsError('Keep the existing backup; use a new deployment work directory')
    backup(backup_path)
    original = entries(backup_path)
    rows = read_json(work / 'additions.json')
    current_pairs = {(s, p) for _, s, p in original}
    occupied = {s for _, s, p in original}
    rows = [row for row in rows if (row['replace'], row['with']) not in current_pairs
            and row['replace'] not in occupied]
    if len({row['replace'] for row in rows}) != len(rows):
        raise ValueError('The plan has duplicate shortcuts; resolve them before deployment')
    binary = work / 'replacements'
    subprocess.run(['clang', '-O2', '-Wall', '-Wextra', '-Werror', '-fobjc-arc',
                    '-framework', 'Foundation', str(resource('native/replacements.m')),
                    '-o', str(binary)], check=True, timeout=60, capture_output=True)
    result = {'status': 'running', 'original_entries': len(original), 'planned': len(rows),
              'verified_added': 0, 'cloud_sync_authorized': True, 'batches': []}
    write_json(ledger, result)
    for offset in range(0, len(rows), 100):
        current = entries()
        if not original.issubset(current):
            raise RuntimeError('Existing replacements changed; stop without overwriting concurrent state')
        used = {s for _, s, p in current}
        batch = [row for row in rows[offset:offset + 100] if row['replace'] not in used]
        path = work / 'replacement-batch.json'
        write_json(path, batch)
        receipt = subprocess.run([str(binary), str(path)], capture_output=True, text=True, timeout=30)
        expected = {(row['replace'], row['with']) for row in batch}
        deadline = time.monotonic() + 10
        while True:
            current = entries()
            actual = {(s, p) for _, s, p in current}
            if expected.issubset(actual) or time.monotonic() >= deadline:
                break
            time.sleep(0.2)
        verified = len(expected & actual)
        result['batches'].append({'offset': offset, 'submitted': len(batch),
                                   'registered': verified, 'native_exit': receipt.returncode,
                                   'native_receipt': receipt.stdout.strip()})
        result['verified_added'] += verified
        result['original_entries_preserved'] = original.issubset(current)
        result['status'] = 'running' if verified == len(batch) and original.issubset(current) else 'stopped'
        write_json(ledger, result)
        if result['status'] == 'stopped':
            raise RuntimeError('Native registration or preservation failed; inspect the external receipt')
    result['status'] = 'completed'
    result['final_entries'] = len(entries())
    result['original_entries_preserved'] = original.issubset(entries())
    result['gui_candidate_ranking_measured'] = False
    write_json(ledger, result)
    return result
