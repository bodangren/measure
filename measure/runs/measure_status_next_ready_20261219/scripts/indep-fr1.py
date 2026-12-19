# Throwaway helper for Task 1.5 (UX browser review, run 12526).
# It reads the live registry of reading-advantage-monorepo and lists each open,
# registered entry in registry order with its link and its first plan task
# markers. It does not import the board code, so it is an independent check of FR-1.
import re
import sys

root = '/home/daniebo/Desktop/reading-advantage-monorepo/measure'
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 12
lines = open(root + '/tracks.md').read().split('\n')
inshelved = False
n = 0
shown = 0
for i, l in enumerate(lines):
    if re.match(r'^#{1,6} ', l):
        inshelved = bool(re.match(r'^#{1,6}\s+Shelved\b', l, re.I))
    m = re.match(r'^- \[([ ~xb])\] (.*)$', l)
    if not m:
        continue
    n += 1
    if m.group(1) == 'x':
        continue
    end = len(lines)
    for j in range(i + 1, len(lines)):
        if re.match(r'^- \[([ ~xb])\] ', lines[j]) or re.match(r'^#{1,6} ', lines[j]):
            end = j
            break
    rng = lines[i:end]
    link = None
    for t in rng:
        mm = re.search(r'\*Link: \[[^\]]*\]\(([^)\s]+)\)\*', t)
        if mm:
            link = mm.group(1)
            break
    if link is None:
        for t in rng:
            mm = re.search(r'Link: \[[^\]]*\]\(([^)\s]+)\)', t)
            if mm:
                link = mm.group(1)
                break
    title = re.search(r'\*\*(.+?)\*\*', m.group(2))
    name = (title.group(1) if title else m.group(2)[:60])[:70]
    print(f"#{n} registry-marker={m.group(1)} {'SHELVED' if inshelved else 'not-shelved'} title={name!r} link={link}")
    if link and not inshelved:
        folder = re.sub(r'^\./', '', link).rstrip('/')
        folder = re.sub(r'/(index|plan)\.md$', '', folder)
        try:
            plan = open(f'{root}/{folder}/plan.md').read().split('\n')
            tasks = [p for p in plan if re.match(r'^- \[([ ~xb])\] ', p)]
            print('   task markers:', ''.join(re.match(r'^- \[(.)\]', t).group(1) for t in tasks))
            for t in tasks:
                mk = re.match(r'^- \[(.)\]', t).group(1)
                if mk != 'x':
                    print('   first not-done:', t[:110])
                    break
        except FileNotFoundError:
            print('   no plan file')
    shown += 1
    if shown >= limit:
        break
