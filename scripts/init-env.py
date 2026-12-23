"""Prepare local configuration without replacing existing values or secrets."""
from pathlib import Path
import re
import secrets

root = Path(__file__).resolve().parents[1]
target = root / '.env'
text = target.read_text() if target.exists() else (root / '.env.example').read_text()
match = re.search(r'^JWT_SECRET=(.*)$', text, re.M)
if not match:
    text += '\nJWT_SECRET=' + secrets.token_urlsafe(48) + '\n'
elif not match[1].strip():
    text = text[:match.start()] + 'JWT_SECRET=' + secrets.token_urlsafe(48) + text[match.end():]
if not target.exists() or target.read_text() != text:
    target.write_text(text)
    target.chmod(0o600)
print('Local .env ready; existing nonempty secrets preserved.')
