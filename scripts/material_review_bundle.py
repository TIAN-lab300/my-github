"""Offline review evidence. Never writes approval or application data."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def build(source, checklist):
    source = Path(source)
    checklist = Path(checklist)
    payload = json.loads(source.read_text(encoding='utf-8'))
    items = []
    for case in payload['cases']:
        sources = {s['id']: s for s in case['sources']}
        for asset in case['assets']:
            bound = sources[asset['source_id']]
            items.append({'case_id': case['id'], 'topic': case['topic'],
                          'asset_id': asset['id'], 'role': asset['role'], 'kind': asset['kind'],
                          'source_id': bound['id'], 'source_version': bound['version'],
                          'asset_sha256': digest(asset), 'source_sha256': digest(bound),
                          'review': {'status': 'pending', 'reviewer': None, 'reviewed_at': None,
                                     'checks': {'correctness': None, 'coverage': None,
                                                'no_answer_leak': None, 'alignment': None,
                                                'teaching_support': None}, 'evidence': None}})
    return {'schema': 'offline-material-review-v1', 'release_status': 'blocked_review_template_only',
            'material_file': source.name, 'material_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'checklist_file': checklist.name, 'checklist_sha256': hashlib.sha256(checklist.read_bytes()).hexdigest(),
            'items': items}


def verify(bundle, source, checklist):
    current = build(source, checklist)
    keys = ('schema', 'material_sha256', 'checklist_sha256')
    if any(bundle.get(k) != current[k] for k in keys):
        raise ValueError('Material or checklist changed: create a new review bundle')
    evidence_keys = ('case_id', 'topic', 'asset_id', 'role', 'kind', 'source_id',
                     'source_version', 'asset_sha256', 'source_sha256')
    rows = bundle.get('items', [])
    if len(rows) != len(current['items']):
        raise ValueError('Review item count changed')
    for actual, expected in zip(rows, current['items']):
        if any(actual.get(k) != expected[k] for k in evidence_keys):
            raise ValueError('Review evidence changed')
    # This verifies binding only; never infers approval from review fields.
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('checklist')
    parser.add_argument('bundle')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    target = Path(args.bundle)
    if args.verify:
        verify(json.loads(target.read_text(encoding='utf-8')), args.source, args.checklist)
        print('PASS evidence binding only; not approval')
    else:
        result = build(args.source, args.checklist)
        with target.open('x', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print('Pending review items:', len(result['items']))
