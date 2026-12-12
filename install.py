#!/usr/bin/env python3
"""Verify the local release and open the interactive Windows/Mac setup wizard."""
import argparse
from pathlib import Path
import subprocess
import sys
import unpack
ARCHIVE = 'claude-vps-desktop-0.3.0-setup14.zip'
SHA256 = '28a8ee092efe0c9f7a157605b28c9c209b99157c62cc00e647457c0358ed1c80'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--destination',type=Path,default=Path.home()/'.claude-vps-installer'/'0.3.0-setup14')
    p.add_argument('--verify-only',action='store_true')
    args,forwarded=p.parse_known_args()
    if not args.verify_only and not any(x in forwarded for x in ('--dedicated-server','--client-only')):
        p.error('Choose --dedicated-server for a new VPS or --client-only for an existing VPS')
    count=unpack.unpack(Path(__file__).with_name(ARCHIVE),args.destination,SHA256)
    print('Archive verified and unpacked:',count,'files.',flush=True)
    print('Illustrated user guide:',args.destination.resolve()/'claude-vps-desktop/references/user-guide.html',flush=True)
    if args.verify_only:
        return
    cmd=[sys.executable,str(args.destination.resolve()/'claude-vps-desktop/scripts/setup.py'),*forwarded]
    if sys.platform=='win32' and '--new-window' not in forwarded:
        cmd.append('--new-window')
    subprocess.run(cmd,check=True)
if __name__=='__main__':
    main()
