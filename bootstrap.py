#!/usr/bin/env python3
"""Download a hash-pinned installer release, then open its existing setup wizard."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse
import urllib.request

MAX_DOWNLOAD=24*1024*1024


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def https_url(value):
    parsed=urllib.parse.urlsplit(value)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError('A public HTTPS release URL without credentials is required')
    return value


def download(url,expected,limit=MAX_DOWNLOAD):
    https_url(url)
    if not re.fullmatch('[a-f0-9]{64}',expected):
        raise ValueError('A pinned SHA-256 is required')
    with urllib.request.urlopen(url,timeout=60) as response:
        https_url(response.geturl())
        data=response.read(limit+1)
    if len(data)>limit:
        raise ValueError('Release file exceeds size limit')
    if sha256(data)!=expected:
        raise ValueError('Release SHA-256 mismatch; nothing executed')
    return data


def prepare(manifest_url,expected,destination):
    raw=download(manifest_url,expected,1024*1024)
    manifest=json.loads(raw)
    files=manifest['files']
    archives=[name for name in files if re.fullmatch(r'claude-vps-desktop-[a-zA-Z0-9.-]+\.zip',name)]
    if manifest.get('version')!=1 or len(archives)!=1 or set(files)!={'install.py','unpack.py',archives[0]}:
        raise ValueError('Unexpected installer release inventory')
    # Verify everything before writing or executing any downloaded script.
    prepared={name:download(urllib.parse.urljoin(manifest_url,name),value) for name,value in files.items()}
    destination=Path(destination).expanduser().absolute()
    for path in (destination,*destination.parents):
        if path.is_symlink():
            raise ValueError('Installer destination must not use symlinks')
    for name,data in prepared.items():
        output=destination/name
        if output.is_symlink() or (output.exists() and (not output.is_file() or output.read_bytes()!=data)):
            raise ValueError('Existing installer differs; select another destination')
    destination.mkdir(parents=True,exist_ok=True)
    for name,data in prepared.items():
        output=destination/name
        if not output.exists():
            with output.open('xb') as f:
                f.write(data)
    return destination/'install.py'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-url',required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--destination',type=Path)
    parser.add_argument('--verify-only',action='store_true')
    args,forwarded=parser.parse_known_args(argv)
    if not args.verify_only and not any(flag in forwarded for flag in ('--dedicated-server','--client-only')):
        parser.error('Choose --dedicated-server (new VPS) or --client-only (existing VPS)')
    destination=args.destination or Path.home()/'.claude-vps-downloads'/args.manifest_sha256[:16]
    entry=prepare(args.manifest_url,args.manifest_sha256,destination)
    command=[sys.executable,str(entry)]
    if args.verify_only:
        command.append('--verify-only')
    command+=forwarded
    print('Release downloaded and hashes verified. Starting the installer...',flush=True)
    return subprocess.call(command)


if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError,KeyError) as error:
        print('Download stopped: '+str(error),file=sys.stderr)
        sys.exit(1)
