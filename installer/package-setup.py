"""Assemble the standalone setup without loading the compressed bundle into RAM."""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

build = Path(__file__).resolve().parent
shell = build / 'SetupBranded.exe'
backend = build / 'Muhawwil-Backend.exe'
setup = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else build.parent / 'Muhawwil-1.0.0-Setup-x64.exe'
temporary = setup.with_suffix('.tmp')
with temporary.open('wb') as output:
    for binary in (shell, backend):
        with binary.open('rb') as source:
            if source.read(2) != b'MZ':
                raise ValueError(f'{binary.name} is not a Windows executable')
            source.seek(0)
            shutil.copyfileobj(source, output, 1024 * 1024)
    output.write(struct.pack('<Q8s', backend.stat().st_size, b'MUHSETUP'))
with temporary.open('rb') as combined, backend.open('rb') as source:
    combined.seek(shell.stat().st_size)
    for chunk in iter(lambda: source.read(1024 * 1024), b''):
        assert combined.read(len(chunk)) == chunk
    assert combined.read() == struct.pack('<Q8s', backend.stat().st_size, b'MUHSETUP')
temporary.replace(setup)
with setup.open('rb') as output:
    checksum = hashlib.file_digest(output, 'sha256').hexdigest()
setup.with_suffix('.sha256').write_text(f'{checksum} *{setup.name}\n', encoding='ascii')
print(f'{setup.name} — {setup.stat().st_size:,} bytes — SHA256 {checksum}')
