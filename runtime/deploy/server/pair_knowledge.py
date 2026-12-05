"""Pair an existing Windows Obsidian share with the prepared CT101 replica.

Preserves existing PC folder type and peers. Credentials stay in their original
local config files. Prepare and verify a vault/config backup before --apply.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import urllib.request
import xml.etree.ElementTree as ET


def local(path, data=None, method=None):
    key = ET.parse(Path(os.environ['LOCALAPPDATA'])/'Syncthing/config.xml').getroot().findtext('gui/apikey')
    req = urllib.request.Request('http://127.0.0.1:8384/rest/'+path,
        data=json.dumps(data).encode() if data is not None else None,
        method=method, headers={'X-API-Key':key,'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=10) as response:
        body = response.read()
        return json.loads(body) if body else None


def remote(path, data=None, method=None):
    source = "import json,urllib.request,xml.etree.ElementTree as ET\n"
    source += "key=ET.parse('/var/lib/karen-syncthing/config.xml').getroot().findtext('gui/apikey')\n"
    source += 'req=urllib.request.Request('+repr('http://127.0.0.1:8384/rest/'+path)
    source += ',data='+repr(json.dumps(data).encode() if data is not None else None)
    source += ',method='+repr(method)+",headers={'X-API-Key':key,'Content-Type':'application/json'})\n"
    source += "with urllib.request.urlopen(req,timeout=10) as r:\n b=r.read(); print(b.decode() if b else 'null')\n"
    result = subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','karen-local',
        'pct','exec','101','--','python3','-'],input=source,text=True,encoding='utf-8',capture_output=True,timeout=20)
    if result.returncode:
        raise RuntimeError('Remote Syncthing API failed: '+result.stderr)
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--folder',required=True)
    parser.add_argument('--backup',type=Path)
    parser.add_argument('--server-address',required=True)
    args = parser.parse_args()
    config = local('config')
    folder = next(f for f in config['folders'] if f['id']==args.folder)
    registered = json.loads((Path(os.environ['APPDATA'])/'obsidian/obsidian.json').read_text())
    assert Path(folder['path']).resolve() in {Path(v['path']).resolve() for v in registered['vaults'].values()}
    windows_id = local('system/status')['myID']
    server_id = remote('system/status')['myID']
    if not args.apply:
        print(json.dumps({'ready':True,'pc_folder_count':len(config['folders']),'server_configured':
            any(f['id']==args.folder for f in remote('config')['folders'])}))
        return
    import zipfile
    assert args.backup and (args.backup/'syncthing-config.xml').is_file()
    with zipfile.ZipFile(args.backup/'vault.zip') as archive:
        assert archive.testzip() is None
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.connect((args.server_address,22000))
        windows_ip = sock.getsockname()[0]
    server = remote('config')
    assert not server['folders'] or all(f['id']==args.folder and f['path']=='/srv/karen-vault' for f in server['folders'])
    device = remote('config/defaults/device')
    device.update(deviceID=windows_id,name='Karen Windows source',addresses=['tcp://'+windows_ip+':22000'],
                  introducer=False,autoAcceptFolders=False)
    remote('config/devices',device,'POST')
    replica = remote('config/defaults/folder')
    replica.update(id=args.folder,label='Karen knowledge replica',path='/srv/karen-vault',type='receiveonly',
        devices=[{'deviceID':windows_id},{'deviceID':server_id}],rescanIntervalS=60,
        fsWatcherEnabled=True,ignorePerms=True,versioning={'type':'simple','params':{'keep':'5'}})
    remote('config/folders',replica,'POST')
    remote('db/ignores?folder='+urllib.parse.quote(args.folder),{'ignore':['(?d).obsidian','(?d).git',
        '(?d).private','(?d).stversions','(?i)*credential*','(?i)*password*','(?i)*secret*',
        '(?i)*token*','(?i)*.pem','(?i)*.key','(?i).env*']},'POST')
    device = local('config/defaults/device')
    device.update(deviceID=server_id,name='Karen CT101 knowledge',addresses=['tcp://'+args.server_address+':22000'],
                  introducer=False,autoAcceptFolders=False)
    local('config/devices',device,'POST')
    folder = local('config/folders/'+urllib.parse.quote(args.folder))
    if not any(d['deviceID']==server_id for d in folder['devices']):
        local('config/folders/'+urllib.parse.quote(args.folder),
              {'devices':folder['devices']+[{'deviceID':server_id}]},'PATCH')
    print(json.dumps({'paired':True,'server_type':'receiveonly','pc_type_preserved':folder['type']}))


if __name__ == '__main__':
    main()
