"""Use tiny fixtures to exercise failure paths without compiling or starting ROS."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / 'cmake/packaging/assemble.py'
spec = importlib.util.spec_from_file_location('assemble', source)
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.revision = 'old'

    def fake_runtime(self, root, *_):
        root.mkdir()
        (root / 'app').write_text(self.revision)

    def build(self):
        with patch.object(bundle, 'runtime', self.fake_runtime):
            bundle.assemble(self.out, self.out, 'standard', False)

    def test_unmanaged(self):
        unrelated = self.out / 'portable'
        unrelated.mkdir()
        (unrelated / 'mine').touch()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertTrue((unrelated / 'mine').exists())

    def test_rollback_and_retry(self):
        self.build()
        self.revision = 'new'
        rename = Path.rename
        failed = False

        def fail_once(path, dest):
            nonlocal failed
            if dest == self.out / 'portable' and not failed:
                failed = True
                raise OSError('failed final rename')
            return rename(path, dest)

        with patch.object(Path, 'rename', fail_once), self.assertRaises(OSError):
            self.build()
        self.assertEqual((self.out / 'runtime/app').read_text(), 'old')
        self.assertEqual((self.out / 'portable/app').read_text(), 'old')
        self.build()
        self.assertEqual((self.out / 'portable/app').read_text(), 'new')

    def test_overlap(self):
        def conflicting_example(root, *_):
            (root / 'app').write_text('duplicate')

        with patch.object(bundle, 'runtime', self.fake_runtime), \
             patch.object(bundle, 'examples', conflicting_example), self.assertRaises(FileExistsError):
            bundle.assemble(self.out, self.out, 'standard', True)
        self.assertFalse((self.out / 'portable').exists())


if __name__ == '__main__':
    unittest.main()
