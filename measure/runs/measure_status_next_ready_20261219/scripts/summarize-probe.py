# Throwaway helper for Task 1.5: print a short summary of a probe JSON file.
# Usage: python3 summarize-probe.py <probe.json> [--hide-text]
import json
import sys

data = json.load(open(sys.argv[1]))
hide = '--hide-text' in sys.argv
print('page', data['which'], 'theme', data['theme'])
for width, entry in data['widths'].items():
    print(f'== {width}px')
    for label in ('initial', 'closed', 'reopened'):
        view = entry.get(label)
        if not view:
            continue
        print(f"  [{label}] innerWidth={view['innerWidth']} docScrollWidth={view['docScrollWidth']} bodyScrollWidth={view['bodyScrollWidth']} "
              f"sideways={'YES' if view['docScrollWidth'] > view['innerWidth'] or view['bodyScrollWidth'] > view['innerWidth'] else 'no'}")
        for s in view['sections']:
            line = s.get('line')
            text = s['lineText']
            if hide and text:
                text = f'<{len(text)} chars>'
            if not s['hasLine']:
                print(f"    {s['repo'][:28]:28} expanded={s['expanded']} NO LINE")
                continue
            print(f"    {s['repo'][:28]:28} expanded={s['expanded']} boardHidden={s['boardHidden']} lines={line['lines']} "
                  f"h={line['height']:.0f} sw/cw={line['scrollWidth']}/{line['clientWidth']} inR={line['insideSectionRight']} inL={line['insideSectionLeft']} "
                  f"belowToggle={line['belowToggle']} contrast={line.get('contrast')} focusable={line['focusableInside']} {line['fontSize']} text={text!r}")
    print('  tab stops:', entry['tabStops'])
    if 'equalsExpected' in entry:
        print('  equalsExpected:', entry['equalsExpected'])
    print('  debugLine:', entry['debugLine'])
