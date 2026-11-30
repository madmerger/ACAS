import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name('scan-dependencies.sh')


class ScanTests(unittest.TestCase):
    def run_scan(self, root, results, **env):
        return subprocess.run(
            ['bash', str(SCRIPT), str(root), str(results)],
            env={**os.environ, **env}, capture_output=True, text=True,
        )

    def test_empty_repository_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source'
            root.mkdir()
            results = Path(directory) / 'results'
            results.mkdir()
            report = results / 'results.sarif'
            report.write_text('stale report')
            result = self.run_scan(root, results)
            self.assertFalse(report.exists())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('SKIP: no dependency sources present', result.stdout)

    def test_dependency_resolution_failure_stops_before_sbom(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source'
            java = root / 'java'
            java.mkdir(parents=True)
            (java / 'pom.xml').touch()
            wrapper = java / 'mvnw'
            wrapper.write_text(
                '#!/bin/sh\ncase "$*" in\n'
                '  *install*) echo RESOLUTION_FAILED; exit 43;;\n'
                '  *) echo UNEXPECTED_SBOM; exit 0;;\nesac\n',
            )
            wrapper.chmod(0o755)
            results = Path(directory) / 'results'
            results.mkdir()
            report = results / 'results.sarif'
            report.write_text('stale report')
            result = self.run_scan(root, results)
            self.assertFalse(report.exists())
        self.assertEqual(result.returncode, 43, result.stderr)
        self.assertIn('RESOLUTION_FAILED', result.stdout)
        self.assertNotIn('UNEXPECTED_SBOM', result.stdout)

    def test_stage_contains_sbom_and_requirements_not_poms(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source'
            java = root / 'java'
            java.mkdir(parents=True)
            (java / 'pom.xml').touch()
            (java / 'child').mkdir()
            (java / 'child/pom.xml').touch()
            (root / 'requirements.txt').write_text('pytest==9.2.0\n')
            wrapper = java / 'mvnw'
            wrapper.write_text('#!/bin/sh\nmkdir -p target\necho sbom > target/bom.json\n')
            wrapper.chmod(0o755)
            bin_dir = Path(directory) / 'bin'
            bin_dir.mkdir()
            docker = bin_dir / 'docker'
            docker.write_text(
                '#!/bin/bash\nset -eu\n'
                'while [[ $# -gt 0 ]]; do\n'
                '  if [[ "$1" == --volume && "$2" == *:/workspace:ro ]]; then\n'
                '    stage=${2%:/workspace:ro}\n'
                '    test -s "$stage/java/bom.json"\n'
                '    test -s "$stage/requirements.txt"\n'
                '    test ! -e "$stage/java/pom.xml"\n'
                '    test ! -e "$stage/java/child/pom.xml"\n'
                '    test ! -e "$stage/java/target"\n'
                '    echo STAGED\n'
                '    exit 1\n'
                '  fi\n  shift\ndone\nexit 99\n',
            )
            docker.chmod(0o755)
            result = self.run_scan(
                root, Path(directory) / 'results', PATH=f'{bin_dir}:{os.environ["PATH"]}',
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('STAGED', result.stdout)


if __name__ == '__main__':
    unittest.main()
