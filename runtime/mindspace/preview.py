"""Local Mindspace review, real Core/Guardian, no adapters or external inference."""
import argparse
from pathlib import Path
import secrets
import threading

from .core import Core, GuardianClient, serve as serve_core
from .guardian import Guardian, serve as serve_guardian


def credential(path):
    if path.is_symlink():
        raise ValueError('Credential symlinks are not accepted')
    if not path.exists():
        import os
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as out:
            out.write(secrets.token_urlsafe(40))
    value=path.read_text().strip()
    if len(value)<32:
        raise ValueError('Invalid local credential')
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=Path('.private/mindspace-v4-local'))
    parser.add_argument('--port',type=int,default=8780)
    args=parser.parse_args()
    if not 0<=args.port<=65535 or args.data.is_symlink():
        parser.error('Invalid loopback port or local data directory')
    args.data.mkdir(parents=True,exist_ok=True)
    operator=credential(args.data/'operator.key')
    internal=credential(args.data/'guardian.key')
    guardian=Guardian(args.data/'audit.sqlite',args.data/'STOP')
    service=serve_guardian(guardian,internal,0)
    thread=threading.Thread(target=service.serve_forever,daemon=True)
    thread.start()
    core=Core(args.data/'world.sqlite',GuardianClient(internal,service.server_port))
    try:
        server=serve_core(core,operator,args.port)
        print(f'Local v4: http://127.0.0.1:{server.server_port}/v4',flush=True)
        print(f'Previous view: http://127.0.0.1:{server.server_port}/',flush=True)
        print(f'Access key file: {(args.data/"operator.key").resolve()}',flush=True)
        print('No adapters, models or production connections. Ctrl+C to stop.',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        core.close();service.shutdown();service.server_close();thread.join(2)


if __name__=='__main__':
    main()
