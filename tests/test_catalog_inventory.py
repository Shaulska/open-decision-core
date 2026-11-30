"""Static inventory cross-check; excluded from semantic mutation scoring."""
import ast
from pathlib import Path
import unittest

from odc.rules import AUDIT_RULES, SPLIT_RULES

ROOT = Path(__file__).resolve().parents[1]


class InventoryTests(unittest.TestCase):
    def test_emitted_codes_and_docs(self):
        tree = ast.parse((ROOT/'odc/core.py').read_text())
        audit = set()
        split = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            if isinstance(node.func, ast.Name) and node.func.id == 'finding':
                arg = node.args[0]
                if isinstance(arg, ast.Constant): audit.add(arg.value)
                elif isinstance(arg, ast.BinOp) and isinstance(arg.left, ast.Constant):
                    prefix = arg.left.value
                    audit.update(prefix+f for f in (
                        ('EVENT_TIME','PUBLISHED_AT','RECEIVED_AT','AVAILABLE_AT') if prefix=='INVALID_'
                        else ('PUBLISHED_AT','RECEIVED_AT','AVAILABLE_AT') if prefix=='LATE_' else ()))
                elif isinstance(arg, ast.Name) and arg.id == 'code':
                    audit.update(('DUPLICATE_EVIDENCE_ID','CONFLICTING_ID'))
                else: self.fail('unknown dynamic finding emitter')
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == 'issues' and node.func.attr == 'add':
                split.add(node.args[0].value)
        self.assertEqual(audit, set(AUDIT_RULES))
        self.assertEqual(split, set(SPLIT_RULES))
        docs = (ROOT/'docs/RULES.md').read_text()
        for code, data in {**AUDIT_RULES, **SPLIT_RULES}.items():
            self.assertIn('| '+chr(96)+code+chr(96)+' | '+data['status']+' | '+data['description']+' | '+data['remedy']+' |', docs)
