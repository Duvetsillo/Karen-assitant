import {lookup} from 'node:dns/promises';
import {BlockList, isIP} from 'node:net';

const blocked = new BlockList();
for (const [network, bits] of [
  ['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8],
  ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.0.2.0', 24],
  ['192.88.99.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15], ['198.51.100.0', 24],
  ['203.0.113.0', 24], ['224.0.0.0', 4], ['240.0.0.0', 4],
] as const) blocked.addSubnet(network, bits);

export function publicUrl(input: string) {
  const url = new URL(input);
  const host = url.hostname.replace(/\.$/, '');
  if (url.protocol !== 'https:' || url.port || url.username || url.password ||
      !host.includes('.') || /\.(?:localhost|local|internal|lan|home|onion)$/i.test(host) ||
      (isIP(host) !== 0 && (isIP(host) !== 4 || blocked.check(host))))
    throw new Error('Introduce una URL HTTPS pública sin credenciales.');
  url.hash = '';
  return url;
}

export async function publicAddress(host: string, resolve: typeof lookup = lookup) {
  const addresses = isIP(host) === 4 ? [{address: host}] : await resolve(host, {family: 4, all: true});
  if (!addresses.length || addresses.some(({address}) => isIP(address) !== 4 || blocked.check(address)))
    throw new Error('Destino no público.');
  return addresses[0].address;
}

export const webTextScript = '(() => ({title: document.title.slice(0, 200), text: (document.body?.innerText ?? "").slice(0, 12000)}))()';

export function untrustedPageText(source: string, result: {title: string; text: string}) {
  return JSON.stringify({kind: 'untrusted_web_content', source, title: result.title, text: result.text});
}
