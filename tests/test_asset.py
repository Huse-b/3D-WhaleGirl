import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AssetTests(unittest.TestCase):
    def test_real_mesh_embedded_materials_and_runtime_budget(self):
        path = ROOT / 'assets' / 'whale.glb'
        self.assertTrue(path.exists(), 'optimized model feature missing')
        data = path.read_bytes()
        magic, version, length = struct.unpack_from('<4sII', data)
        self.assertEqual((magic, version, length), (b'glTF', 2, len(data)))
        size, kind = struct.unpack_from('<I4s', data, 12)
        self.assertEqual(kind, b'JSON')
        doc = json.loads(data[20:20 + size])
        self.assertGreater(len(doc.get('meshes', [])), 0)
        self.assertGreater(len(doc.get('materials', [])), 0)
        self.assertGreater(len(doc.get('images', [])), 0)
        for image in doc['images']:
            self.assertIn('bufferView', image)
            self.assertNotIn('uri', image)
        triangles = sum(doc['accessors'][p['indices']]['count'] // 3
                        for mesh in doc['meshes'] for p in mesh['primitives'])
        self.assertGreater(triangles, 1000)
        self.assertLessEqual(triangles, 200000)
        self.assertFalse(doc.get('skins'), 'static source must not claim a finished rig')
        report = json.loads((ROOT / 'artifacts' / 'model-audit.json').read_text(encoding='utf-8'))
        self.assertTrue(all(max(i['size']) <= 2048 for i in report['output']['images']))


if __name__ == '__main__':
    unittest.main()
