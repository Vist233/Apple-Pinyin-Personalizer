"""Prepare a complete private corpus archive and an additive dictionary plan."""

import hashlib
import json
import plistlib
import re
import sqlite3
import subprocess
from collections import Counter

from pypinyin import lazy_pinyin

from .native import resource
from .storage import LEXICON, checksum, write_json


def dictionary_plan(targets, existing):
    """Keep occupied shortcuts; give homophones distinct alternative codes."""
    occupied = {shortcut for shortcut, phrase in existing}
    grouped = {}
    for target, frequency in targets.items():
        syllables = lazy_pinyin(target)
        if not all(re.fullmatch('[a-z]+', value) for value in syllables):
            continue
        shortcut = ''.join(syllables)
        grouped.setdefault(shortcut, []).append((target, frequency))
    additions, conflicts = [], []
    used = occupied | set(grouped)
    for shortcut, choices in sorted(grouped.items()):
        choices.sort(key=lambda item: (-item[1], len(item[0]), item[0]))
        for index, (phrase, frequency) in enumerate(choices):
            row = {'replace': shortcut, 'with': phrase, 'frequency': frequency}
            if (shortcut, phrase) in existing:
                continue
            if shortcut in occupied or index:
                digest = hashlib.sha256(phrase.encode()).hexdigest().translate(
                    str.maketrans('0123456789abcdef', 'abcdefghijklmnop'))
                alternative = shortcut + 'zz' + digest[:8]
                if (alternative, phrase) in existing:
                    continue
                while alternative in used:
                    alternative += 'z'
                used.add(alternative)
                conflicts.append({**row, 'alternative': alternative})
                row['replace'] = alternative
            additions.append(row)
    return additions, conflicts


def prepare_supplement(source, work, replacements):
    source = source.expanduser().resolve(strict=True)
    if work == source or source in work.parents:
        raise ValueError('Put private output outside the source corpus')
    archive = work / 'source-archive'
    archive.mkdir(mode=0o700)
    paths = sorted(path for path in source.rglob('*.md')
                   if source in path.resolve().parents)
    texts, manifest = [], []
    for path in paths:
        data = path.read_bytes()
        relative = path.relative_to(source)
        target = archive / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        texts.append(data.decode('utf-8-sig'))
        manifest.append({'source': str(relative), 'sha256': hashlib.sha256(data).hexdigest()})
    binary = work / 'tokenize'
    subprocess.run(['swiftc', '-O', '-module-cache-path', str(work / 'swift-cache'),
                    str(resource('native/tokenize.swift')), '-o', str(binary)],
                   check=True, timeout=90, capture_output=True)
    payload = ''.join(json.dumps({'text': text}) + '\n' for text in texts)
    result = subprocess.run([str(binary)], input=payload, text=True, capture_output=True,
                            check=True, timeout=60)
    token_lists = [json.loads(line) for line in result.stdout.splitlines()]
    if len(token_lists) != len(paths):
        raise RuntimeError('Tokenizer did not return every source document')
    words = Counter(word for tokens in token_lists for word in tokens
                    if re.fullmatch(r'[\u4e00-\u9fff]{2,12}', word))
    spans = Counter(span for text in texts for span in re.findall(r'[\u4e00-\u9fff]+', text)
                    if 4 <= len(span) <= 20)
    targets = words + spans
    additions, conflicts = dictionary_plan(targets, replacements)
    with sqlite3.connect(f'file:{LEXICON}?mode=ro', uri=True) as current:
        with sqlite3.connect(work / 'current-lexicon.db') as copy:
            current.backup(copy)
    write_json(work / 'sources.json', manifest)
    write_json(work / 'all-targets.json', targets)
    write_json(work / 'additions.json', additions)
    write_json(work / 'conflicts.json', conflicts)
    with (work / 'Text Substitutions.plist').open('wb') as output:
        plistlib.dump([{'replace': row['replace'], 'with': row['with']} for row in additions], output)
    if any(checksum(source / row['source']) != row['sha256'] for row in manifest):
        raise RuntimeError('A source changed during preparation; do not deploy this plan')
    summary = {'source_files': len(paths), 'source_files_archived': len(manifest),
               'unique_word_tokens': len(words), 'unique_phrase_spans': len(spans),
               'unique_targets': len(targets), 'planned_additions': len(additions),
               'alternative_codes_for_conflicts': len(conflicts), 'active_dictionary_changed': False,
               'review_status': 'automatic extraction, not individually reviewed',
               'source_hashes_unchanged': True}
    write_json(work / 'supplement-summary.json', summary)
    return summary
