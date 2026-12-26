export interface SongFacts { year?: number; album?: string; tracks?: number; position?: number; genre?: string; guests: string[] }
export interface ListeningFacts { liked: boolean; minutes: number; artistMinutes: number; artistRank?: number; firstTime: boolean }
export interface CommentSong { title: string; artist?: string; album?: string }
type Line = [id: string, text: string];
const say = (value: string) => value.replace(/[«»\r\n]/g, ' ').replace(/\s*[(\[](?:feat|ft|with)\b[^)\]]*[)\]]/gi, '').replace(/\s+/g, ' ').trim().slice(0, 80);

/** Every line states something known about this song or about his own listening. Nothing is guessed. */
export function commentLines(song: CommentSong, mine: ListeningFacts, facts: SongFacts | undefined, now = new Date()): Line[] {
  const title = say(song.title), artist = say(song.artist ?? ''), album = say(song.album ?? '');
  const lines: Line[] = [], add = (id: string, ...texts: string[]) => texts.forEach((text, index) => lines.push([`${id}-${index}`, text]));
  if (mine.liked) add('liked', `Esta es de tus favoritas. Buena elección.`, `«${title}», de las que tienes con corazón. No falla.`, `Ya decía yo que ibas a volver a esta.`);
  if (artist && mine.artistRank === 1) add('top', `Otra vez ${artist}. Es a quien más escuchas, y se nota.`, `${artist} sigue en el primer puesto contigo.`);
  else if (artist && mine.artistRank && mine.artistRank <= 5) add('top5', `${artist} está entre los cinco que más escuchas.`, `Cuando suena ${artist}, ya sé que va en serio.`);
  if (artist && mine.artistMinutes >= 60) add('hours', `Llevas ${mine.artistMinutes >= 90 ? `unas ${Math.round(mine.artistMinutes / 60)} horas` : 'más de una hora'} de ${artist} conmigo.`);
  if (mine.firstTime && !mine.liked) add('new', `Esta no te la había oído. ¿Te gusta? Si sí, di «dale like».`, `Primera vez que la pones conmigo. A ver qué tal.`);
  if (!mine.liked && mine.minutes >= 12) add('repeat', `Esta la repites bastante y no tiene corazón. ¿Se lo ponemos?`, `Para no tenerla en favoritas, la pones mucho.`);
  if (facts?.year) {
    const age = now.getFullYear() - facts.year;
    if (age === 0) add('fresh', `Esta es de este mismo año. Estás al día.`);
    else if (age >= 5) add('age', `«${title}» es de ${facts.year}. Ya tiene unos ${age} años y ahí sigue.`, `${facts.year}. Cómo pasa el tiempo.`);
    else add('year', `Esta salió en ${facts.year}.`);
  }
  if (facts?.guests.length) add('guest', `Aquí también está ${say(facts.guests[0])}. Buena compañía.`);
  if (facts?.position === 1 && album) add('opener', `Con esta abre «${album}».`);
  if (facts?.position && facts.tracks && facts.position === facts.tracks && album) add('closer', `Con esta cierra «${album}».`);
  if (facts?.tracks && album && album !== title) add('album', `Es de «${album}», que trae ${facts.tracks} canciones. ¿Lo has oído entero?`);
  return lines;
}
/** A fresh kind of comment each time; the generic ones only when nothing is known. */
export function chooseComment(lines: Line[], recent: string[], random = Math.random): Line | undefined {
  const kind = (id: string) => id.split('-')[0], last = recent.slice(-3).map(kind);
  const fresh = lines.filter(([id]) => !recent.includes(id) && !last.includes(kind(id)));
  const kinds = [...new Set(fresh.map(([id]) => kind(id)))];
  if (!kinds.length) return;
  const chosen = kinds[Math.min(kinds.length - 1, Math.floor(random() * kinds.length))], options = fresh.filter(([id]) => kind(id) === chosen);
  return options[Math.min(options.length - 1, Math.floor(random() * options.length))];
}
