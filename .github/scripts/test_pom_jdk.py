import importlib.util
from pathlib import Path
import tempfile
import unittest


spec = importlib.util.spec_from_file_location('jdk', Path(__file__).with_name('pom-jdk.py'))
jdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jdk)


class JdkTests(unittest.TestCase):
    def read(self, properties):
        with tempfile.TemporaryDirectory() as directory:
            pom = Path(directory) / 'pom.xml'
            pom.write_text('<project xmlns="http://maven.apache.org/POM/4.0.0">'
                           f'<properties>{properties}</properties></project>')
            return jdk.jdk_version(pom)

    def test_java_version(self):
        self.assertEqual(self.read('<java.version>25</java.version>'), '25')

    def test_release_takes_precedence(self):
        self.assertEqual(self.read('<maven.compiler.release>26</maven.compiler.release>'
                                   '<java.version>21</java.version>'), '26')

    def test_property_reference(self):
        self.assertEqual(self.read('<maven.compiler.release>${java.version}</maven.compiler.release>'
                                   '<java.version>25</java.version>'), '25')

    def test_absent_pom_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(jdk.jdk_version(Path(directory) / 'pom.xml'), '21')

    def test_unknown_or_circular_target_fails(self):
        for properties in ('', '<java.version>${java.version}</java.version>',
                           '<java.version>${unknown}</java.version>'):
            with self.subTest(properties=properties), self.assertRaises(ValueError):
                self.read(properties)
