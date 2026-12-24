import assert from 'node:assert/strict';
import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import plugin, { append, clean } from './index.mjs';

const now = new Date(2027, 0, 3, 9, 5);
async function folder(t) {
  const value = await mkdtemp(path.join(os.tmpdir(), 'memory-note-'));
  t.after(() => rm(value, { recursive: true, force: true }));
  return value;
}

test('appends to today and keeps what was there', async t => {
  const dir = await folder(t), file = path.join(dir, '2027-01-03.md');
  await writeFile(file, '');
  await append('Dayver prefiere café sin azúcar.', { folder: dir, now });
  await append('Decidió usar la RTX 2060.', { folder: dir, now });
  assert.equal((await append('Decidió usar la RTX 2060.', { folder: dir, now })).duplicate, true);
  assert.equal(await readFile(file, 'utf8'),
    '# Notas de Karen 2027-01-03\n\n- 09:05 Dayver prefiere café sin azúcar.\n- 09:05 Decidió usar la RTX 2060.\n');
  assert.deepEqual(await readdir(dir), ['2027-01-03.md']);
});

test('a note is one plain line', () => {
  assert.equal(clean('# Título\n- otra <!-- x --> [[Red]] `rm`'), 'Título - otra !-- x -- Red rm');
});

test('rejects credentials, card numbers and invalid sizes', () => {
  for (const text of ['La contraseña del wifi es abc12345', 'password: abcd', 'Dayver indicó que la clave de prueba del wifi era Sintetica-4821.',
    'El 24 de diciembre, Sintetica-4821 quedó como contraseña del wifi', 'La clave fue caballo batería grapa',
    'Usa el PIN 4821 en la puerta', 'El código de la alarma: gato', 'token=abcdef', 'Tarjeta 4111 1111 1111 1111',
    'ghp_abcdefghijklmnopqrstu', 'hola', 'x'.repeat(401), 7, null]) assert.throws(() => clean(text));
  for (const text of ['Dayver quiere cambiar la contraseña del router este mes', 'Decidió guardar sus claves en Vaultwarden en 2026',
    'Su reunión es el 24 de diciembre a las 15:30', 'Usa Proxmox en 192.168.100.242']) assert.ok(clean(text), text);
});

test('stops at the daily limit', async t => {
  const dir = await folder(t);
  for (let i = 0; i < 40; i++) await append(`Recuerdo número ${i}`, { folder: dir, now });
  await assert.rejects(append('Uno más de la cuenta', { folder: dir, now }));
});

test('registers one tool that accepts only text', async () => {
  const tools = [];
  plugin.register({ registerTool: tool => tools.push(tool) });
  assert.deepEqual(tools.map(tool => tool.name), ['memory_note']);
  await assert.rejects(tools[0].execute('1', { text: 'Texto válido', path: '../AGENTS.md' }));
});
