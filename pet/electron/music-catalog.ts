import { songKey } from '../shared/music.js';
import type { SongFacts } from '../shared/music-comments.js';
import { isSpotifyTrack, type LikedSong } from './spotify-library.js';

/** Real songs and dates from Deezer's public catalogue: no account, no user data. */
export interface CatalogSong { key: string; title: string; artist: string; album?: string; because?: string }
export type ReadJson = (path: string) => Promise<any>;
export const readCatalog: ReadJson = async path => {
  const response = await fetch(`https://api.deezer.com${path}`, { headers: { 'User-Agent': 'PersonalMusicPlayer/1.0' },
    signal: AbortSignal.timeout(8000), redirect: 'error', credentials: 'omit' });
  if (!response.ok) throw new Error(`Respuesta ${response.status}.`);
  const text = await response.text();
  if (text.length > 1_000_000) throw new Error('Respuesta demasiado grande.');
  const value = JSON.parse(text);
  if (value?.error) throw new Error('El catálogo no respondió.');
  return value;
};
const fold = (value: string) => songKey(value, '').slice(0, -1);
const query = (values: Record<string, string>) => new URLSearchParams(values).toString();
const VERSION = /\b(?:karaoke|instrumental|slowed|sped up|nightcore|reverb|live|en vivo|remix|acoustic|acapella|christmas|navidad|cover|tribute|edit|mixed|interlude|skit)\b/i;
const COMPILATION = /\b(?:viral|hits|playlist|now that|best of|greatest|party|workout|summer|winter|christmas|navidad|various)\b/i;

async function artistId(name: string, read: ReadJson): Promise<{ id: number; name: string } | undefined> {
  const found = await read(`/search/artist?${query({ q: name, limit: '5' })}`);
  const match = (found.data ?? []).find((item: any) => typeof item?.name === 'string' && Number.isSafeInteger(item.id) && fold(item.name) === fold(name));
  return match && { id: match.id, name: match.name };
}
export interface TasteForPicks { favorites: string[]; frequent: string[]; known: Set<string> }
/** `same` asks for a song by that artist; otherwise for something close. */
export interface Near { artist: string; same?: boolean }
/** One real song he has not heard here. */
export async function recommendSong(taste: TasteForPicks, near: Near | undefined, read: ReadJson = readCatalog, random = Math.random): Promise<CatalogSong | undefined> {
  const take = <T>(items: T[]): T => items[Math.min(items.length - 1, Math.floor(random() * items.length))];
  const seeds = near ? [near.artist] : [...new Set([...taste.favorites, ...taste.frequent])];
  for (let attempt = 0; attempt < 4 && seeds.length; attempt++) {
    const wanted = take(seeds), seed = await artistId(wanted, read);
    seeds.splice(seeds.indexOf(wanted), 1);
    if (!seed) continue;
    const related = near?.same ? [] : ((await read(`/artist/${seed.id}/related?limit=8`)).data ?? []).filter((item: any) => Number.isSafeInteger(item?.id) && typeof item.name === 'string');
    // Half of the time another song by someone he already plays, otherwise a neighbour.
    const artists = near?.same ? [seed] : near || random() < .5 ? related : [seed, ...related];
    while (artists.length) {
      const artist = artists[0] === seed ? seed : take(artists) as { id: number; name: string };
      artists.splice(artists.indexOf(artist), 1);
      const songs = ((await read(`/artist/${artist.id}/top?limit=20`)).data ?? []).filter((item: any) =>
        typeof item?.title === 'string' && item.title.length <= 120 && fold(String(item.artist?.name ?? '')) === fold(artist.name) &&
        !VERSION.test(item.title) && !taste.known.has(songKey(item.title, artist.name)));
      if (songs.length) {
        const song = take(songs.slice(0, 8)) as any, album = String(song.album?.title ?? '');
        return { key: songKey(song.title, artist.name), title: song.title, artist: artist.name,
          album: album && !COMPILATION.test(album) ? album : undefined,
          because: near?.same ? undefined : artist === seed ? `escuchas a ${seed.name}` : `va en la línea de ${seed.name}` };
      }
      if (artists.length < related.length - 3) break;
    }
  }
}
/** Albums that carry the song, best first, for finding its Spotify link. */
export async function albumsOf(song: { title: string; artist: string; album?: string }, read: ReadJson = readCatalog): Promise<string[]> {
  const found = await read(`/search?${query({ q: `artist:"${song.artist.replace(/"/g, ' ')}" track:"${song.title.replace(/\s*[(\[](?:feat|ft|with)\b.*$/i, '').replace(/"/g, ' ')}"`, limit: '15' })}`);
  const names = (found.data ?? []).filter((item: any) => songKey(String(item?.title ?? ''), item?.artist?.name) === songKey(song.title, song.artist))
    .map((item: any) => String(item.album?.title ?? '')).filter((name: string) => name && !COMPILATION.test(name));
  return [...new Set<string>([...(song.album ? [song.album] : []), ...names])].slice(0, 3);
}
/** Facts for a comment. Reissued songs carry a misleading date, so old or doubtful years are left out. */
export async function songFacts(song: { title: string; artist?: string; album?: string }, read: ReadJson = readCatalog, now = new Date()): Promise<SongFacts | undefined> {
  if (!song.artist) return;
  const plain = song.title.replace(/\s*[(\[](?:feat|ft|with)\b.*$/i, '').replace(/"/g, ' ');
  const found = await read(`/search?${query({ q: `artist:"${song.artist.replace(/"/g, ' ')}" track:"${plain}"`, limit: '10' })}`);
  const same = (found.data ?? []).filter((item: any) => Number.isSafeInteger(item?.id) && songKey(String(item.title ?? ''), item.artist?.name) === songKey(song.title, song.artist));
  const hit = same.find((item: any) => song.album && fold(String(item.album?.title ?? '')) === fold(song.album)) ?? undefined;
  if (!hit) return;
  const track = await read(`/track/${hit.id}`), albumId = track.album?.id;
  const album = Number.isSafeInteger(albumId) ? await read(`/album/${albumId}`) : undefined;
  const year = Number(String(track.release_date ?? '').slice(0, 4)), registered = Number(String(track.isrc ?? '').slice(5, 7)) + 2000;
  const dated = year >= 2012 && year <= now.getFullYear() && Math.abs(registered - year) <= 1 &&
    !/remaster|deluxe|expanded|anniversary|edition|version/i.test(`${song.title} ${song.album ?? ''}`);
  const count = Number(album?.nb_tracks), position = Number(track.track_position), genre = album?.genres?.data?.[0]?.name;
  return { year: dated ? year : undefined, album: song.album, tracks: count > 3 && count < 60 ? count : undefined,
    position: position > 0 && position <= count ? position : undefined, genre: typeof genre === 'string' ? genre.slice(0, 40) : undefined,
    guests: (track.contributors ?? []).map((item: any) => String(item?.name ?? '')).filter((name: string) => name && fold(name) !== fold(song.artist!)).slice(0, 3) };
}
export async function findLink(song: CatalogSong, find: (song: LikedSong) => Promise<string | undefined>, read: ReadJson = readCatalog): Promise<string | undefined> {
  for (const album of await albumsOf(song, read)) {
    const uri = await find({ ...song, album, likedAt: 0 });
    if (isSpotifyTrack(uri)) return uri;
  }
}
