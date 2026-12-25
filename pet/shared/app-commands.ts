/** Apps Karen may open when asked. Fixed list: the model never chooses what runs. */
export const APPS = {
  spotify: { name: 'Spotify', id: 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify', process: 'Spotify.exe',
    // Includes how the local recognizer writes it: "espotifai", "Potifal".
    said: 'e?s?poti ?[fc][a-z]{0,3}' },
} as const;
export type AppName = keyof typeof APPS;

/** Real speech arrives as "Habras Spotify" or "Ahora es Spotify".
 * Recognize a complete request to open one of the apps, and nothing else. */
export function appCommand(text: string): AppName | undefined {
  if (text.length > 120) return undefined;
  const said = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[¿?¡!.,:;"«»]+/g, ' ').replace(/\s+/g, ' ').trim()
    .replace(/^(?:(?:hola|oye|ey|hey|ok) )?(?:(?:karen|caren) )?(?:por favor )?/, '')
    .replace(/(?: (?:por favor|porfa|karen|gracias|ahora|ya))+$/, '');
  for (const name of Object.keys(APPS) as AppName[])
    if (new RegExp(`^(?:(?:me )?(?:puedes|podrias) |quiero que |necesito que )?(?:me )?(?:h?a[bdgv]r[ae]s?|ahora es|abreme|abrir|abrirme|inicia|iniciar|lanza)(?: (?:el|mi|la (?:app|aplicacion)(?: de)?))? ${APPS[name].said}$`).test(said)) return name;
  return undefined;
}
