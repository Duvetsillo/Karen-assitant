"""Replace only collect_sources after matching its expected deployed source."""
import ast
import base64
import json
from pathlib import Path
import subprocess


def function(source):
    tree=ast.parse(source)
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='collect_sources')
    return ast.get_source_segment(source,node)


def main():
    runtime=Path(__file__).resolve().parents[2]
    current=(runtime/'server_assistant.py').read_text(encoding='utf-8')
    # Explicit known baseline, not inferred from a changing Git HEAD.
    old="""def collect_sources(secrets, period='today', now=None):
    sources, failures = {}, []
    for name, reader in (
            ('calendario', lambda: calendar_read(secrets['icloud'], period, now)),
            ('correo', lambda: GmailReader(secrets['gmail']).search())):
        try:
            sources[name] = reader()
        except Exception:
            # Service/library exceptions can embed credentials or private URLs.
            failures.append(name)
    return sources, failures"""
    code='EXPECTED='+repr(old)+'\nNEW='+repr(function(current))+'\n'+r'''
import ast,datetime,hashlib,json,os,pathlib,shutil
path=pathlib.Path('/opt/karen-tools/server_assistant.py');source=path.read_text();info=path.stat()
node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='collect_sources')
assert ast.get_source_segment(source,node)==EXPECTED, 'Deployed function differs; review required'
lines=source.splitlines(keepends=True)
updated=''.join(lines[:node.lineno-1])+NEW+'\n'+''.join(lines[node.end_lineno:])
compile(updated,str(path),'exec')
backup=pathlib.Path('/var/lib/karen/backups')/('source-reads-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
backup.mkdir(mode=0o700);shutil.copy2(path,backup/path.name)
temporary=path.with_name('server_assistant.source-reads-tmp.py')
with temporary.open('x') as out:out.write(updated);out.flush();os.fsync(out.fileno())
os.chmod(temporary,info.st_mode & 0o777);os.chown(temporary,info.st_uid,info.st_gid);os.replace(temporary,path)
print(json.dumps({'installed':True,'backup':str(backup),'function':'collect_sources',
 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'restarted_services':0}))
'''
    result=subprocess.run(['ssh','-T','karen-local','pct','exec','101','--','python3','-'],
        input=code,text=True,capture_output=True,timeout=20)
    if result.returncode:
        print(json.dumps({'installed':False,'error':'source_read_patch_failed_review_required'}))
        return 1
    print(result.stdout.strip())
    return 0


if __name__=='__main__':
    raise SystemExit(main())
