"""Verify archive hashes without extracting or touching application data."""
import argparse
import hashlib
import json
from pathlib import PurePosixPath
from zipfile import ZipFile


def verify(path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate archive entries')
        for name in names:
            parts = PurePosixPath(name)
            if parts.is_absolute() or '..' in parts.parts or '\\' in name or ':' in name:
                raise ValueError('Unsafe archive path')
        manifests = set(names) & {'package-manifest.json', 'content-manifest.json'}
        if len(manifests) != 1:
            raise ValueError('Expected exactly one manifest')
        manifest_name = manifests.pop()
        manifest = json.loads(archive.read(manifest_name))
        if set(names) != set(manifest['files']) | {manifest_name}:
            raise ValueError('Manifest does not match archive entries')
        for name, digest in manifest['files'].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError('Hash mismatch: ' + name)
        print('PASS', manifest['package_type'], len(manifest['files']), 'files')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive')
    verify(parser.parse_args().archive)
