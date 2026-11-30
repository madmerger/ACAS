import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location(
    'sarif', Path(__file__).with_name('normalize-sarif.py'),
)
sarif = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sarif)


class NormalizeTests(unittest.TestCase):
    def test_container_paths_and_generated_sbom(self):
        data = [
            {'artifactLocation': {'uri': 'file:///workspace/java/bom.json', 'uriBaseId': 'old'}},
            {'artifactLocation': {'uri': '/workspace/tools/oracle/requirements.txt'}},
            {'artifactLocation': {'uri': 'already/relative.txt'}},
        ]
        sarif.normalize(data)
        self.assertEqual(data[0]['artifactLocation'], {'uri': 'java/pom.xml'})
        self.assertEqual(data[1]['artifactLocation']['uri'], 'tools/oracle/requirements.txt')
        self.assertEqual(data[2]['artifactLocation']['uri'], 'already/relative.txt')

    def test_empty_document(self):
        data = {'runs': []}
        sarif.normalize(data)
        self.assertEqual(data, {'runs': []})

    def test_embedded_source_references(self):
        data = {'help': {'markdown': '| sbom:/workspace/java/bom.json |',
                         'text': 'lockfile:/workspace/tools/oracle/requirements.txt'}}
        sarif.normalize(data)
        self.assertEqual(data['help']['markdown'], '| sbom:java/pom.xml |')
        self.assertEqual(data['help']['text'], 'lockfile:tools/oracle/requirements.txt')

    def test_run_artifact_table(self):
        data = {'runs': [{'artifacts': [
            {'location': {'uri': 'file:///workspace/java/bom.json', 'uriBaseId': 'old'}},
            {'location': {'uri': '/workspace/tools/oracle/requirements.txt'}},
            {'location': {'uri': 'https://example.com/schema.json'}},
        ]}]}
        sarif.normalize(data)
        locations = [artifact['location'] for artifact in data['runs'][0]['artifacts']]
        self.assertEqual(locations, [
            {'uri': 'java/pom.xml'},
            {'uri': 'tools/oracle/requirements.txt'},
            {'uri': 'https://example.com/schema.json'},
        ])
