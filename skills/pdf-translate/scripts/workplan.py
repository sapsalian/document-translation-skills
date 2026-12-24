#!/usr/bin/env python3
"""Prepare stable, non-overlapping page assignments and safely merge translation fragments."""
import argparse
import hashlib
import json
from pathlib import Path
from content import parse
from source import load


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def atomic(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(value, encoding='utf-8')
    tmp.replace(path)


def prepare(a):
    work = a.work
    work.mkdir(parents=True, exist_ok=True)
    planfile = work / 'plan.json'
    sha = digest(a.pdf)
    if planfile.exists():
        plan = json.loads(planfile.read_text(encoding='utf-8'))
        if plan['sha256'] != sha:
            raise SystemExit('다른 원본의 작업 폴더입니다.')
        print('기존 계획 유지:', planfile)
        return
    segs, pages, repeated = load(a.pdf)
    count = len(pages)
    if not count or a.chunk_pages < 1:
        raise SystemExit('원본/묶음 크기를 확인하세요.')
    ends = list(range(a.chunk_pages, count, a.chunk_pages)) + [count]
    if a.break_after:
        ends = sorted(set(map(int, a.break_after.split(','))) | {count})
        if ends[0] < 1 or ends[-1] != count:
            raise SystemExit('묶음 경계가 원본 쪽 범위를 벗어났습니다.')
    parts = []
    lo = 1
    for end in ends:
        name = f'part-{lo:04d}-{end:04d}'
        own = [s for s in segs if lo <= s['page'] <= end]
        parts.append({'start': lo, 'end': end, 'fragment': f'{name}.txt',
                      'source': f'{name}.json', 'ids': [s['id'] for s in own],
                      'word_count': sum(p['words'] for p in pages[lo-1:end])})
        atomic(work / f'{name}.json', json.dumps(own, ensure_ascii=False, indent=2))
        lo = end + 1
    plan = {'source_name': a.pdf.name, 'sha256': sha, 'pages': pages,
            'repeated_lines': repeated, 'parts': parts}
    atomic(planfile, json.dumps(plan, ensure_ascii=False, indent=2))
    print(f'{count}쪽 / {len(parts)}묶음: {planfile}')


def merge(a):
    work = a.work
    plan = json.loads((work / 'plan.json').read_text(encoding='utf-8'))
    if digest(a.pdf) != plan['sha256']:
        raise SystemExit('원본이 계획과 일치하지 않습니다.')
    lay = work / 'layout.json'
    figs = json.loads(lay.read_text(encoding='utf-8')).get('figures', {}).values() if lay.exists() else []
    def in_fig(sg):   # check.py와 같은 기준: 그림 영역 안 글자와 수식 줄은 문단 번호를 요구하지 않는다
        x, y = (sg['box'][0] + sg['box'][2]) / 2, (sg['box'][1] + sg['box'][3]) / 2
        return any(f['page'] == sg['page'] and f['box'][0] <= x <= f['box'][2] and f['box'][1] <= y <= f['box'][3] for f in figs)
    chunks = []; carried = set()   # 앞 묶음 끝 문단이 가져간 이 묶음 첫 쪽 번호
    for part in plan['parts']:
        fp = work / part['fragment']
        if not fp.is_file():
            raise SystemExit(f'미완료 묶음: {fp.name}')
        pages, skips = parse(fp)
        if len(pages) != part['end'] - part['start'] + 1:
            raise SystemExit(f'{fp.name}: @page 수 불일치')
        assigned = set(part['ids'])
        seen = {i for p in pages for bs in p.values() for b in bs for i in b['ids']}
        excluded = set(skips) | carried
        if seen & excluded:
            raise SystemExit(f'{fp.name}: 번역/skip 중복 {sorted(seen & excluded)}')
        need = {sg['id'] for sg in json.loads((work / part['source']).read_text(encoding='utf-8')) if sg['kind'] == '글' and not in_fig(sg)}
        missing = need - seen - excluded
        # Scan-only pages may have manually assigned IDs for manual comparison.
        def scan_id(i):
            n = int(i.split('-')[0])
            return part['start'] <= n <= part['end'] and not plan['pages'][n-1]['words']
        # 쪽 경계에 걸친 마지막 문단은 다음 쪽 번호를 함께 가진다(그 문단이 시작한 묶음에 둔다)
        spill = {i for p in pages for bs in p.values() for b in bs if set(b['ids']) & assigned
                 for i in b['ids'] if i not in assigned and int(i.split('-')[0]) == part['end'] + 1}
        foreign = {i for i in seen | excluded if i not in assigned and i not in spill and i not in carried and not scan_id(i)}
        carried = spill
        if missing or foreign:
            raise SystemExit(f'{fp.name}: 누락 {sorted(missing)}, 소유권 밖/잘못된 번호 {sorted(foreign)}')
        for p in pages:
            for bs in p.values():
                for b in bs:
                    if not b['text'].strip():
                        raise SystemExit(f'{fp.name}: 빈 블록 {b["line"]}행')
        chunks.append(fp.read_text(encoding='utf-8').rstrip())
    atomic(work / 'content.txt', '\n\n'.join(chunks) + '\n')
    print(f'{len(chunks)}묶음 통합 완료: {work / "content.txt"} (번역 의미는 별도 검수)')


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest='action', required=True)
for action, fn in [('prepare', prepare), ('merge', merge)]:
    p = sub.add_parser(action)
    p.add_argument('pdf', type=Path)
    p.add_argument('work', type=Path)
    p.set_defaults(fn=fn)
    if action == 'prepare':
        p.add_argument('--chunk-pages', type=int, default=8)
        p.add_argument('--break-after', help='문맥을 고려한 묶음 끝 쪽 번호, 예: 6,13,21')
a = ap.parse_args()
a.fn(a)
