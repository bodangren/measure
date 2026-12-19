# Throwaway helper for Task 1.5 (run 12526): rebuild the expected `Next ready:` line
# from the raw files, without the board code, and compare it with the loader line.
# The title and the task text come from the live monorepo files and stay out of the repo,
# so this script prints only match/mismatch and lengths.
import re

root = '/home/daniebo/Desktop/reading-advantage-monorepo/measure'
expected = open('/home/daniebo/.local/share/measure-board-private/preview-next-ready/expected-line.txt').read().rstrip('\n')

tracks = open(root + '/tracks.md').read().split('\n')
entry = next(l for l in tracks if l.startswith('- [ ] **Track: Auth Adapter With Two Modes**'))
title = re.search(r'\*\*(.+?)\*\*', entry).group(1)
title = re.sub(r'^(Track|Program):\s+', '', title).strip()

plan = open(root + '/tracks/auth_adapter_20261219/plan.md').read().split('\n')
task = next(l for l in plan if re.match(r'^- \[ \] ', l))
text = re.sub(r'^- \[ \] ', '', task)
collapsed = re.sub(r'\s+', ' ', text).strip()
label = collapsed[:140] + '…' if len(collapsed) > 140 else collapsed
line = f'Next ready: {title} · {label}'
print('rebuilt line equals loader line:', line == expected)
print('rebuilt length', len(line), 'task text length', len(collapsed), 'label length', len(label))
