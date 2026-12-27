"""No function of the generator hides another one of the same name.  python -m unittest windows.generator.test_names"""
import ast
import collections
import unittest
from pathlib import Path


class Names(unittest.TestCase):
    def test_each_name_is_given_once_in_a_file(self):
        for path in sorted(Path(__file__).parent.glob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for body in [tree.body] + [node.body for node in tree.body if isinstance(node, ast.ClassDef)]:
                names = collections.Counter(node.name for node in body if isinstance(node, (ast.FunctionDef, ast.ClassDef)))
                self.assertEqual([name for name, times in names.items() if times > 1], [], path.name)


if __name__ == '__main__':
    unittest.main()
