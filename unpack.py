#!/usr/bin/env python3
"""Verify and safely unpack the portable package. No installers are executed."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import zipfile

def safe_name(name):
    if not name or '\\' in name or ':' in name or '\x00' in name or name.startswith('/'):
        raise ValueError('Unsafe ZIP name: '+repr(name))
    parts = tuple(name.split('/'))
    if any(p in ('', '.', '..') for p in parts):
        raise ValueError('Unsafe ZIP name: '+repr(name))
    if any(p in ('.','..') or p.endswith((' ', '.')) or re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?', p) for p in parts):
        raise ValueError('Unsafe ZIP name: '+repr(name))
    if parts[0] != 'claude-vps-desktop':
        raise ValueError('Unexpected archive root')
    return parts

def unpack(archive, destination, expected_sha256):
    if hashlib.sha256(archive.read_bytes()).hexdigest().lower() != expected_sha256.lower():
        raise ValueError('Archive SHA-256 mismatch; nothing extracted.')
    destination = destination.resolve()
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        names = [e.filename for e in entries]
        if len(names) != len({x.casefold() for x in names}):
            raise ValueError('Duplicate ZIP entry')
        if sum(e.file_size for e in entries) > 20*1024*1024:
            raise ValueError('Archive exceeds package size limit')
        for item in entries:
            safe_name(item.filename)
            if item.is_dir() or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError('Package must contain regular files only')
        manifest_name = 'claude-vps-desktop/PACKAGE-MANIFEST.json'
        manifest = json.loads(z.read(manifest_name))
        expected_names = {manifest_name} | {'claude-vps-desktop/'+x for x in manifest['files']}
        if set(names) != expected_names:
            raise ValueError('ZIP inventory does not match manifest')
        prepared = []
        for item in entries:
            data = z.read(item)
            relative = item.filename.removeprefix('claude-vps-desktop/')
            if item.filename != manifest_name and hashlib.sha256(data).hexdigest() != manifest['files'][relative]:
                raise ValueError('File hash mismatch: '+relative)
            output = destination.joinpath(*safe_name(item.filename))
            if not output.resolve().is_relative_to(destination):
                raise ValueError('Destination symlink escapes extraction folder')
            if output.exists() and (not output.is_file() or output.read_bytes() != data):
                raise ValueError('Existing file differs; choose an empty destination: '+str(output))
            prepared.append((output, data))
        # All paths, existing files and hashes were verified before the first write.
        for output, data in prepared:
            output.parent.mkdir(parents=True, exist_ok=True)
            if not output.exists():
                with output.open('xb') as f:
                    f.write(data)
    return len(prepared)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--destination', type=Path, required=True)
    p.add_argument('--sha256', required=True)
    p.add_argument('--setup', action='store_true', help='After verification, start the interactive Windows/Mac installer.')
    p.add_argument('--dedicated-server', action='store_true')
    p.add_argument('--host')
    p.add_argument('--identity')
    p.add_argument('--admin-user')
    args = p.parse_args()
    if args.setup and not args.dedicated_server:
        p.error('--setup requires explicit --dedicated-server; otherwise unpack only.')
    print('Verified and extracted', unpack(args.archive, args.destination, args.sha256), 'files. Nothing installed yet.')
    if args.setup:
        command = [sys.executable, str(args.destination.resolve()/'claude-vps-desktop/scripts/setup.py'), '--dedicated-server']
        for flag, value in [('--host',args.host),('--identity',args.identity),('--admin-user',args.admin_user)]:
            if value:
                command += [flag,value]
        if sys.platform == 'win32':
            command.append('--new-window')
        subprocess.run(command,check=True)

if __name__ == '__main__':
    main()
