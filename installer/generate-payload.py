"""Build the NSIS file list and progress checkpoints from the owned payload."""
from pathlib import Path

build = Path(__file__).resolve().parent
root = build / 'payload'
files = []
for path in sorted(root.rglob('*')):
    relative = path.relative_to(root)
    if not path.is_file() or {'.runtime', '__pycache__'}.intersection(relative.parts):
        continue
    if path.suffix in {'.pyc', '.pyo'} or path.name == 'preferences.json' or path.name.startswith('history.sqlite3'):
        continue
    if any(char in str(relative) for char in '"$\n\r'):
        raise ValueError(f'Unsupported install path: {relative}')
    files.append((relative, path.stat().st_size))

total = sum(size for _, size in files)
written = 0
progress = 15
parent = None
lines = ['  !insertmacro Report 15', '  ClearErrors']
for relative, size in files:
    if parent != relative.parent:
        parent = relative.parent
        destination = '$INSTDIR' if parent == Path('.') else f'$INSTDIR\\{parent}'
        lines.append(f'  SetOutPath "{destination}"')
    lines.append(f'  File "payload\\{relative}"')
    written += size
    percent = 15 + 82 * written // total
    if percent > progress:
        lines.extend(('  ${If} ${Errors}', '    SetErrorLevel 1', '    Abort', '  ${EndIf}', f'  !insertmacro Report {percent}', '  ClearErrors'))
        progress = percent
lines.append('  SetOutPath "$INSTDIR"')
(build / 'install-payload.nsh').write_text('\n'.join(lines) + '\n', encoding='utf-8-sig')
