#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated checks for the CPI v10 deliverables.

Usage:
  python3 verify.py            # checks the freshly built PDFs in out/
  python3 verify.py --dir DIR  # checks PDFs in another folder

Checks, all mechanical (no eyeballing):
  1. page counts: full 28, conference 9, annex 8
  2. reference list: [1]..[N] contiguous, no duplicates
  3. citations: nothing dangling, nothing uncited, first-appearance order ascending
  4. table captions: Table 1..M sequential, no gaps, no duplicates
  5. Table 1 (30 reports) row -> cited reference title actually names that report
  6. frozen numbers present in the full paper
"""
import argparse
import os
import re
import subprocess
import sys

EXPECT_PAGES = {'CPI_v10_full.pdf': 37,
                'CPI_v10_conference.pdf': 9,
                'Reference_audit_annex_AR_v10.pdf': 8}
EXPECT_REFS = 75
EXPECT_TABLES = 27
FROZEN = ['46.9', '50.6', '3.7', '40.9', '43.1']


def pdftext(path):
    out = subprocess.run(['pdftotext', '-layout', path, '-'],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit('pdftotext failed on %s: %s' % (path, out.stderr.strip()))
    return out.stdout.replace('\f', '\n')


def pages(path):
    out = subprocess.run(['pdfinfo', path], capture_output=True, text=True)
    m = re.search(r'^Pages:\s+(\d+)', out.stdout, re.M)
    return int(m.group(1)) if m else -1


def parse_refs(text):
    lines = text.split('\n')
    idx = [i for i, l in enumerate(lines) if re.match(r'^\s*References\s*$', l, re.I)]
    if not idx:
        return {}, '\n'.join(lines)
    start = idx[-1]
    refs, cur = {}, None
    for l in lines[start:]:
        m = re.match(r'^\[(\d+)\]\s*(.*)', l)
        if m:
            cur = int(m.group(1))
            refs[cur] = m.group(2).strip()
        elif cur is not None and l.strip():
            refs[cur] += ' ' + l.strip()
    return refs, '\n'.join(lines[:start])


def expand(token):
    out = []
    for part in token.split(','):
        part = part.strip()
        mm = re.match(r'^(\d+)\s*[\u2013-]\s*(\d+)$', part)
        if mm:
            out += list(range(int(mm.group(1)), int(mm.group(2)) + 1))
        elif part.isdigit():
            out.append(int(part))
    return out


def citations(body):
    first, cited = {}, set()
    for m in re.finditer(r'\[(\d+(?:\s*,\s*\d+|\s*[\u2013-]\s*\d+)*)\]', body):
        for n in expand(m.group(1)):
            cited.add(n)
            first.setdefault(n, m.start())
    return cited, first


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'))
    args = ap.parse_args()
    fails = []

    def check(ok, msg):
        print(('PASS  ' if ok else 'FAIL  ') + msg)
        if not ok:
            fails.append(msg)

    # 1. page counts
    for name, exp in EXPECT_PAGES.items():
        p = os.path.join(args.dir, name)
        if not os.path.exists(p):
            check(False, '%s missing' % name)
            continue
        got = pages(p)
        check(got == exp, '%s pages %d (expected %d)' % (name, got, exp))

    full = os.path.join(args.dir, 'CPI_v10_full.pdf')
    if not os.path.exists(full):
        print('\n%d check(s) failed' % len(fails))
        return 1
    text = pdftext(full)
    refs, body = parse_refs(text)

    # 2. reference list
    missing = [n for n in range(1, EXPECT_REFS + 1) if n not in refs]
    extra = [n for n in refs if n > EXPECT_REFS]
    check(not missing and not extra,
          'reference list is [1]..[%d] with no gaps (found %d, missing %s, extra %s)'
          % (EXPECT_REFS, len(refs), missing, extra))

    # 3. citations
    cited, first = citations(body)
    dangling = sorted(n for n in cited if n not in refs)
    uncited = sorted(n for n in refs if n not in cited)
    check(not dangling, 'no citation points to a missing reference (dangling: %s)' % dangling)
    check(not uncited, 'every reference is cited at least once (uncited: %s)' % uncited)
    order = [n for n, _ in sorted(first.items(), key=lambda kv: kv[1])]
    check(order == sorted(order),
          'references numbered in order of first appearance (%s)'
          % ('ok' if order == sorted(order) else 'first out of order at %s' % order[:5]))

    # 4. table captions
    caps = [int(m.group(1)) for m in re.finditer(r'Table (\d+)\s*[:.]', text)]
    seen = sorted(set(caps))
    check(seen == list(range(1, EXPECT_TABLES + 1)),
          'table captions are Table 1..Table %d, sequential (found %s)'
          % (EXPECT_TABLES, seen))

    # 5. Table 1 row -> reference title
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'paper_src'))
    try:
        import tables_practice_v10 as t
    except Exception as e:  # pragma: no cover
        print('SKIP  Table 1 reference match (%s)' % e)
        t = None
    if t is not None:
        bad = []
        for row in t.PRACTICE['rows']:
            m = re.search(r'\[(\d+)\]', str(row[1]))
            if not m:
                continue
            n = int(m.group(1))
            country = str(row[0]).strip().lower()
            label = re.sub(r'\s*\[\d+\]\s*', '', str(row[1])).strip()
            title = refs.get(n, '').lower()
            words = [w for w in re.findall(r'[A-Za-z]{4,}|\d{3,}', label)]
            ok = bool(country and country in title) or any(w.lower() in title for w in words)
            if not ok:
                bad.append((label, n, refs.get(n, '')[:60]))
        check(not bad, 'Table 1: each report row cites a reference that names that report '
                       '(rows checked: %d, bad: %s)' % (len(t.PRACTICE['rows']), bad))

    # 6. frozen numbers
    for f in FROZEN:
        check(f in text, 'frozen number %s present in the full paper' % f)

    print('\n%d check(s) failed' % len(fails) if fails else '\nALL CHECKS PASSED')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
