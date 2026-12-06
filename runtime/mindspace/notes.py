"""Create-only Linux note sink. Not registered as a tool or enabled in production.

The administrator supplies a dedicated directory descriptor; no model supplies
paths. Guardian approval and the synchronization/ACL checks remain prerequisites.
"""
import os
import stat
import uuid

from server_knowledge import SENSITIVE_TEXT


def create_note(directory_fd, note_id, content, *, mode=0o600):
    """Create one UTF-8 Markdown file without replacing notes or following links.

    Requires Linux dir_fd/O_NOFOLLOW. Unsupported platforms fail closed. The
    caller owns the descriptor and must hold an exact Guardian authorization.
    UUID filenames deliberately exclude arbitrary user/model paths.
    """
    if os.open not in os.supports_dir_fd or not hasattr(os, 'O_NOFOLLOW'):
        raise PermissionError('Secure note writes require dir_fd and O_NOFOLLOW')
    if mode not in {0o600, 0o644}:
        raise ValueError('Unreviewed note mode')
    if not isinstance(note_id, str) or str(uuid.UUID(note_id)) != note_id:
        raise ValueError('Expected canonical note UUID')
    if not isinstance(content, str) or not content.strip():
        raise ValueError('Empty note')
    data = content.encode('utf-8')
    if len(data) > 65536 or '\x00' in content or SENSITIVE_TEXT.search(content):
        raise ValueError('Sensitive or excessive note content')
    if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
        raise ValueError('Expected dedicated directory descriptor')
    name = note_id + '.md'
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 mode, dir_fd=directory_fd)
    # Never retry automatically after I/O failure: a partial file may exist.
    # It must be inspected by administration rather than overwritten or deleted.
    with os.fdopen(fd, 'wb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.fsync(directory_fd)
    return {'id': note_id, 'filename': name, 'bytes': len(data),
            'created': True, 'synchronized': False}
