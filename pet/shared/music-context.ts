import { chooseMusicSession, type MusicSnapshot } from './music.js';

const OPEN = '[karen-musica]', CLOSE = '[/karen-musica]';
const BLOCK = /\s*\[karen-musica\]\n[\s\S]{1,1500}?\n\[\/karen-musica\]/g;
const ABOUT_MUSIC = /\b(?:music|cancion|tema musical|temazo|artista|cantante|rapero|banda|album|disco|playlist|lista de reproduccion|spotify|suena|sonando|escuch|oyendo|canta|reggaeton|rap|trap|rock|bachata|salsa|dembow|mis gustos|que me gusta|ponme algo|recomiend)/;
// Greetings, company and mood: moments in which what he hears matters.
const ABOUT_NOW = /^(?:karen )?(?:hola|hey|buenas|buenos dias|que tal)\b|\b(?:como (?:estas|va|andas|me ves)|que (?:haces|hago|estoy haciendo)|aburrid|triste|feliz|content[oa]\b|cansad|animad|animo|concentr|relaj|estres|ambiente|fiesta|entren(?:o|ando|ar)|gimnasio|acompaname)/;
export interface MusicTaste { likes: { title: string; artist?: string }[]; artists: string[] }
const clean = (text: string) => text.replace(/[\r\n\[\]<>`«»]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80);
const name = (song: { title: string; artist?: string }) => `«${clean(song.title)}»${song.artist ? ' de ' + clean(song.artist) : ''}`;

/** What the model may know about his music for this message. Data, never orders.
 * Tastes travel only when he talks about music. */
export function musicContext(text: string, snapshot: MusicSnapshot, taste: () => MusicTaste | undefined): { block: string; names: string[] } {
  const none = { block: '', names: [] };
  if (!snapshot.enabled || text.trimStart().startsWith('/')) return none;
  const said = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[¿?¡!.,;:]+/g, ' ').replace(/\s+/g, ' ').trim();
  const about = ABOUT_MUSIC.test(said);
  const active = chooseMusicSession(snapshot.sessions, snapshot.activeId);
  const song = active?.status === 'playing' ? active : undefined;
  // Anything else is answered without it: a small model gets distracted.
  if (!about && !(song && ABOUT_NOW.test(said))) return none;
  const lines = [song ? `Suena ahora: ${name(song)}${snapshot.liked ? ' (le dio me gusta)' : ''}.` : 'Ahora no suena música.'];
  const names = song ? [song.title, song.artist ?? ''] : [];
  const known = about ? taste() : undefined;
  if (known?.likes.length) lines.push(`Canciones con me gusta: ${known.likes.slice(0, 10).map(name).join('; ')}.`);
  if (known?.artists.length) lines.push(`Artistas que más escucha: ${known.artists.slice(0, 8).map(clean).join(', ')}.`);
  if (known) names.push(...known.likes.flatMap(like => [like.title, like.artist ?? '']), ...known.artists);
  return { block: `\n\n${OPEN}\n${lines.join('\n')}\n${CLOSE}`, names: names.filter(value => value.length > 2) };
}
export const withoutMusicContext = (text: string) => text.replace(BLOCK, '');
