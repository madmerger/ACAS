"""Map container artifact locations back to repository source paths."""

import json
from pathlib import Path
import sys
import tempfile


def normalize(value):
    if isinstance(value, dict):
        for key in ('artifactLocation', 'location'):
            location = value.get(key, {})
            uri = location.get('uri', '')
            for prefix in ('file:///workspace/', '/workspace/'):
                if uri.startswith(prefix):
                    uri = uri[len(prefix):]
                    location['uri'] = 'java/pom.xml' if uri == 'java/bom.json' else uri
                    location.pop('uriBaseId', None)
                    break
        for key in ('text', 'markdown'):
            if isinstance(value.get(key), str):
                for source in ('sbom', 'lockfile'):
                    value[key] = value[key].replace(
                        f'{source}:/workspace/java/bom.json', f'{source}:java/pom.xml',
                    ).replace(f'{source}:/workspace/', f'{source}:')
        for child in value.values():
            normalize(child)
    elif isinstance(value, list):
        for child in value:
            normalize(child)


if __name__ == '__main__':
    path = Path(sys.argv[1])
    data = json.loads(path.read_text())
    normalize(data)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as output:
        json.dump(data, output)
    Path(output.name).replace(path)
