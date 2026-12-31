#!/usr/bin/env bash
# Verify the actual delivery, not an intermediate or a symlink target.
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path
import hashlib
import json
import struct
import subprocess

site = Path('../../../site/assets')
for local, public in [('launch-film-3d.mp4', 'launch-film-3d.mp4'),
                      ('launch-film-3d-poster.jpg', 'launch-film-3d-poster.jpg'),
                      ('captions.vtt', 'launch-film-3d.vtt')]:
    a, b = Path(local), site / public
    assert a.is_file() and not a.is_symlink(), a
    assert b.is_file() and not b.is_symlink(), b
    digest = hashlib.sha256(a.read_bytes()).hexdigest()
    assert digest == hashlib.sha256(b.read_bytes()).hexdigest(), local
    print('IDENTICAL REGULAR FILES', local, a.stat().st_size, digest)
probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                           '-show_format', '-of', 'json', 'launch-film-3d.mp4']))
print(json.dumps(probe, indent=2))
video = next(s for s in probe['streams'] if s['codec_type'] == 'video')
assert (video['width'], video['height'], video['nb_frames'], video['r_frame_rate']) == (1920, 1080, '4080', '60/1')
assert video['duration'] == '68.000000'
assert not Path('rendered-film.mp4').exists()
atoms = []
with Path('launch-film-3d.mp4').open('rb') as stream:
    while header := stream.read(8):
        size, kind = struct.unpack('>I4s', header)
        consumed = 8
        if size == 1:
            size = struct.unpack('>Q', stream.read(8))[0]
            consumed = 16
        atoms.append(kind.decode('ascii'))
        if size == 0:
            break
        assert size >= consumed
        stream.seek(size - consumed, 1)
assert atoms.index('moov') < atoms.index('mdat'), atoms
print('FASTSTART: PASS', atoms)
PY
ffmpeg -nostdin -v error -xerror -i launch-film-3d.mp4 -f null -
echo 'FULL DECODE: PASS'
python3 -B audit.py
