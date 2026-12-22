"""Write interiors/*.json one item to a line, so that two versions can be compared."""
import json


def text_of(interior):
    head = ',\n '.join('%s: %s' % (json.dumps(key), json.dumps(value)) for key, value in interior.items() if key != 'items')
    items = ',\n  '.join(json.dumps(item) for item in interior['items'])
    return '{\n %s,\n "items": [\n  %s\n ]\n}\n' % (head, items)
