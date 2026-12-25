import { describe, expect, it, vi } from 'vitest';
import { openApp } from '../electron/open-app';
import { appCommand } from '../shared/app-commands';
import { canSendMessage } from '../shared/local-commands';

describe('opening apps by request', () => {
  it('recognizes complete requests, typed or spoken', () => {
    for (const text of ['abre Spotify', 'Karen, abre Spotify.', '¿Me puedes abrir Spotify, por favor?', '¿Puedes abrir Spotify?', 'Ábreme Spotify',
      'oye Karen abre la aplicación de Spotify', 'quiero que abras spotify', 'Abre espotifai', 'Inicia Spotify ya',
      'Karen, abres Spotify.', 'Karen, ¿me puedes abrir el Spotify?', '¡Abre mi Spotify, por favor!', 'Karen Agres Potifal.', 'Adres Spotify.', 'Karen, avres potical.', '¿Habras Spotify?', 'Ahora es Spotify, Karen.']) expect(appCommand(text), text).toBe('spotify');
  });
  it('ignores mentions, negations and longer instructions', () => {
    for (const text of ['Spotify', 'no abras Spotify', '¿Qué es Spotify?', 'cierra Spotify', 'abre Spotify y borra mis listas', 'ayer abrí Spotify',
      'abre la puerta', 'abre Discord', 'dile a Diego que abra Spotify', 'abre spotify.exe & calc', 'cuando abres Spotify suena', 'no abras Spotify', 'ahora es tarde', 'Karen, abres por mi fe', 'abre el portátil', 'abre mi correo', '', 'abre '.repeat(60) + 'spotify']) expect(appCommand(text), text).toBeUndefined();
  });
  it('works without a connection to the server', () => {
    expect(canSendMessage('Karen, abre Spotify', 'disconnected')).toBe(true);
    expect(canSendMessage('¿Qué es Spotify?', 'disconnected')).toBe(false);
  });
  it('only claims success when the app is running', async () => {
    const launch = vi.fn(async () => {}), wait = async () => {};
    let checks = 0;
    expect(await openApp('spotify', { launch, wait, running: async () => ++checks > 3 })).toBe('Listo, Spotify está abierto.');
    expect(launch).toHaveBeenCalledExactlyOnceWith('SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify');
    expect(await openApp('spotify', { launch, wait, running: async () => false })).toContain('no lo veo abierto');
    expect(await openApp('spotify', { launch: async () => { throw new Error('x'); }, wait, running: async () => true })).toContain('no me dejó');
  });
});
