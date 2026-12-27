"""What was read out of the long lists of the map, kept in windows/work: reading them through takes longer than making a home."""
import functools
import os
import pickle
from pathlib import Path

WORK = Path(__file__).resolve().parent.parent / 'work'


def kept(name, source):
    """For a function of one file: what it gives is read back as long as that file has the same size and time."""
    def around(make):
        @functools.lru_cache(maxsize=None)
        def get(lists):
            path, file = Path(lists) / source, WORK / (name + '.pickle')
            mark = path.stat().st_size, int(path.stat().st_mtime)
            if file.exists():
                try:
                    known, found = pickle.loads(file.read_bytes())
                    if known == mark:
                        return found
                except (EOFError, pickle.UnpicklingError, ValueError):
                    pass                                 # half written: made again
            found = make(lists)
            WORK.mkdir(exist_ok=True)
            part = file.with_suffix('.%d.part' % os.getpid())
            part.write_bytes(pickle.dumps((mark, found), protocol=5))
            try:
                part.replace(file)
            except PermissionError:                      # another process reads it, which has the same in it
                part.unlink()
            return found
        return functools.wraps(make)(get)
    return around


@kept('boxes_of_models', 'levels.models.tsv')
def boxes(lists):
    """{model: [its lowest corner, its highest]}."""
    out = {}
    with open(Path(lists) / 'levels.models.tsv', encoding='utf-8') as lines:
        next(lines)
        for line in lines:
            name, *_, x0, y0, z0, x1, y1, z1 = line.split('\t', 11)[:11]
            out.setdefault(name, [[float(v) for v in end] for end in ((x0, y0, z0), (x1, y1, z1))])
    return out
