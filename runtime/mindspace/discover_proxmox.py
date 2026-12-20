"""Read one explicitly authorized LXC through an existing SSH profile."""
import argparse
from http.client import HTTPConnection
from ipaddress import ip_address
import json
from pathlib import Path
import re
import subprocess
import time


def observe(profile, guest):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,62}', profile) or not 1 <= guest <= 999999999:
        raise ValueError('Invalid SSH profile or LXC ID')

    def read(*args):
        return subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', profile, *args],
                              capture_output=True, text=True, check=True, timeout=10).stdout.strip()

    state = read('pct', 'status', str(guest))
    if state not in {'status: running', 'status: stopped'}:
        raise ValueError('Unexpected Proxmox status')
    status = state.split()[-1]
    addresses = read('pct', 'exec', str(guest), '--', 'hostname', '-I').split() if status == 'running' else []
    if len(addresses) > 12:
        raise ValueError('Unexpected interface inventory')
    addresses = [str(ip_address(address)) for address in addresses]
    return {'profile': profile, 'guest': guest, 'status': status, 'addresses': addresses}


def store(port, token, evidence):
    if not 1 <= port <= 65535 or not re.fullmatch(r'[!-~]{32,256}', token):
        raise ValueError('Invalid Core port or credential')
    connection = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        connection.request('POST', '/api/devices',
                           json.dumps({'action': 'observe-proxmox', 'observation': evidence}),
                           {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        with connection.getresponse() as response:
            content = response.read(8193)
            if response.status != 200 or len(content) > 8192:
                raise PermissionError('Core did not accept the observation')
            return json.loads(content)['id']
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ssh-profile', required=True)
    parser.add_argument('--guest', type=int, required=True)
    parser.add_argument('--core-port', type=int, required=True)
    parser.add_argument('--operator-file', type=Path, required=True)
    options = parser.parse_args()
    started = time.monotonic()
    evidence = observe(options.ssh_profile, options.guest)
    device = store(options.core_port, options.operator_file.read_text().strip(), evidence)
    print(json.dumps({'id': device, 'guest': evidence['guest'], 'status': evidence['status'],
                      'address_count': len(evidence['addresses']), 'seconds': round(time.monotonic() - started, 3)}))


if __name__ == '__main__':
    main()
