"""Read the reactor's Java release target for setup-java."""

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


def jdk_version(pom):
    if not pom.exists():
        return '21'
    properties = ET.parse(pom).find('{*}properties')
    values = {} if properties is None else {
        node.tag.split('}')[-1]: (node.text or '').strip() for node in properties
    }
    target = values.get('maven.compiler.release', values.get('java.version', ''))
    seen = set()
    while target.startswith('${') and target.endswith('}') and target not in seen:
        seen.add(target)
        target = values.get(target[2:-1], '')
    if not re.fullmatch(r'\d+(\.\d+)*', target):
        raise ValueError(f'{pom}: cannot resolve maven.compiler.release or java.version')
    return target


if __name__ == '__main__':
    print(jdk_version(Path(sys.argv[1] if len(sys.argv) > 1 else 'java/pom.xml')))
