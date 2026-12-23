"""Checks of check_interiors.py: a right interior passes, and each way of being wrong is found. usage: test_check_interiors.py"""
import copy
import json
import os

import check_interiors as checks

WRONG = {                                                # what is done to a right interior: words the problem must have
    'no author': (lambda i: i.pop('author'), 'lacks author'),
    'an unknown key': (lambda i: i.update(script='x'), 'unknown keys: script'),
    'a turn that is no rotation': (lambda i: i['items'][0].update(rotation=[0, 0, 0, 2]), 'unit quaternion'),
    'a number that is none': (lambda i: i['items'][0].update(position=[float('nan'), 0, 0]), 'no position'),
    'a path as a model': (lambda i: i['items'][0].update(model='../../x'), 'no model name'),
    'furniture outside': (lambda i: i['items'][0]['position'].__setitem__(0, 0), 'outside the rooms'),
    'no outer door': (lambda i: i.update(items=[x for x in i['items'] if not x.get('door')]), 'needs an outer door'),
    'an opening without a door': (lambda i: i['openings'].append({**i['openings'][0], 'low': i['rooms'][0]['high'], 'high': i['rooms'][0]['high']}), 'neither a door'),
    'a door that hangs nowhere': (lambda i: next(x for x in i['items'] if x.get('door'))['position'].__setitem__(1, 0), 'hangs in no opening'),
    'half a building': (lambda i: i.pop('doorways'), 'both a cutout and doorways'),
    'too much furniture': (lambda i: i.update(items=i['items'][:1] * (checks.MOST_ITEMS + 1)), 'items'),
    'text that breaks the index': (lambda i: i.update(name='a | b'), 'name must be one line'),
    'a test by nobody': (lambda i: i.update(tested=''), 'tested must be one line'),
    'a room inside out': (lambda i: i['rooms'][0].update(low=i['rooms'][0]['high'], high=i['rooms'][0]['low']), 'rooms are not boxes'),
}


def main():
    with open(os.path.join(checks.FOLDER, 'farmhouse.json')) as f:
        right = json.load(f)
    results = {'a right interior has no problems': not checks.problems_of('farmhouse', right),
               'a bad file name is found': any('file name' in p for p in checks.problems_of('Farm House', right)),
               'two interiors at one door are found': len(checks.shared_doors({'one': right, 'two': right})) == 1}
    for label, (spoil, words) in WRONG.items():
        spoilt = copy.deepcopy(right)
        spoil(spoilt)
        results['%s is found' % label] = any(words in problem for problem in checks.problems_of('farmhouse', spoilt))
    for label, passed in results.items():
        print('PASS ' if passed else 'FAIL ', label)
    print('ALL OK' if all(results.values()) else 'FAILED')
    return 0 if all(results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
