/** Apps Karen may open when asked. Fixed list: the model never chooses what runs. */
export const APPS = {
  spotify: { name: 'Spotify', id: 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify', process: 'Spotify.exe',
    // Includes how the recognizer may write it.
    said: 'e?spotif(?:y|i|ai|ay|ey)' },
} as const;
export type AppName = keyof typeof APPS;

/** Recognize a complete request to open one of the apps, and nothing else. */
export function appCommand(text: string): AppName | undefined {
  if (text.length > 120) return undefined;
  const said = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[¿?¡!.,:;"«»]+/g, ' ').replace(/\s+/g, ' ').trim()
    .replace(/^(?:(?:hola|oye|ey|hey|ok) )?(?:(?:karen|caren) )?(?:por favor )?/, '')
    .replace(/(?: (?:por favor|porfa|karen|gracias|ahora|ya))+$/, '');
  for (const name of Object.keys(APPS) as AppName[])
    if (new RegExp(`^(?:(?:me )?(?:puedes|podrias) |quiero que |necesito que )?(?:me )?(?:abre|abreme|abras|abrir|abrirme|inicia|iniciar|lanza)(?: la (?:app|aplicacion)(?: de)?)? ${APPS[name].said}$`).test(said)) return name;
  return undefined;
}
