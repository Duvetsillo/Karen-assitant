import { songKey, type MediaSession } from '../shared/music.js';

export interface LikedSong { key: string; title: string; artist?: string; album?: string; uri?: string; likedAt: number }
const TRACK = /^spotify:track:[A-Za-z0-9]{22}$/;
export const isSpotifyTrack = (uri: unknown): uri is string => typeof uri === 'string' && TRACK.test(uri);
export type ReadPage = (url: string) => Promise<string>;
const HOSTS = ['musicbrainz.org', 'open.spotify.com'];

/** Anonymous reads from two fixed public sites. Busy servers get a second chance. */
export const readPage: ReadPage = async url => {
  if (!HOSTS.includes(new URL(url).hostname)) throw new Error('Sitio no permitido.');
  for (let attempt = 0; ; attempt++) {
    const response = await fetch(url, { headers: { 'User-Agent': 'PersonalMusicPlayer/1.0', 'Accept-Language': 'en' },
      signal: AbortSignal.timeout(12000), redirect: 'error', credentials: 'omit' });
    if (response.ok) {
      const text = await response.text();
      if (text.length > 4_000_000) throw new Error('Respuesta demasiado grande.');
      return text;
    }
    if (attempt >= 3 || ![429, 503].includes(response.status)) throw new Error(`Respuesta ${response.status}.`);
    await new Promise(resolve => setTimeout(resolve, 2500 * (attempt + 1)));
  }
};

/** Windows reports a song by name only. Find its Spotify link through its album.
 * Returns undefined when it is not listed; throws when a site did not answer. */
export async function findSpotifyTrack(song: LikedSong, read: ReadPage = readPage, pause = () => new Promise<void>(r => setTimeout(r, 1200))): Promise<string | undefined> {
  if (!song.artist || !song.album) return;
  const quote = (value: string) => value.replace(/[\\"]/g, ' ').trim();
  const album = quote(song.album.replace(/\s*[(\[].*$/, '')) || quote(song.album);
  const query = `release:"${album}" AND artist:"${quote(song.artist)}"`;
  const found = JSON.parse(await read(`https://musicbrainz.org/ws/2/release?${new URLSearchParams({ query, fmt: 'json', limit: '12' })}`));
  const groups = [...new Set<string>((found.releases ?? []).map((r: any) => r['release-group']?.id).filter((id: unknown) => typeof id === 'string' && /^[\w-]{36}$/.test(id)))].slice(0, 2);
  for (const group of groups) {
    await pause();
    const releases = await read(`https://musicbrainz.org/ws/2/release?release-group=${group}&inc=url-rels&fmt=json&limit=100`);
    const albums = [...new Set([...releases.matchAll(/open\.spotify\.com\/album\/([A-Za-z0-9]{22})/g)].map(match => match[1]))].slice(0, 4);
    for (const id of albums) {
      const page = /__NEXT_DATA__"[^>]*>(.*?)<\/script>/s.exec(await read(`https://open.spotify.com/embed/album/${id}`));
      const tracks = page ? JSON.parse(page[1])?.props?.pageProps?.state?.data?.entity?.trackList : undefined;
      const hit = Array.isArray(tracks) ? tracks.find(t => typeof t?.title === 'string' && isSpotifyTrack(t.uri) &&
        songKey(t.title, String(t.subtitle ?? '').replace(/\u00a0/g, ' ')) === song.key) : undefined;
      if (hit) return hit.uri;
    }
    await pause();
  }
}

export interface LikesStore {
  pendingLinks(now: number): LikedSong[];
  setLink(key: string, uri: string | undefined, now: number): void;
}
/** One lookup at a time, in the background. Failures are retried on the next run. */
export class LinkFinder {
  private running = false; private again = false;
  constructor(private store: () => LikesStore | undefined, private find: typeof findSpotifyTrack = findSpotifyTrack, private pause = () => new Promise<void>(r => setTimeout(r, 1500))) {}
  async run() {
    if (this.running) { this.again = true; return; }
    this.running = true;
    try {
      do {
        this.again = false;
        for (const song of this.store()?.pendingLinks(Date.now()) ?? []) {
          try { this.store()?.setLink(song.key, await this.find(song), Date.now()); } catch { /* The site did not answer. */ }
          await this.pause();
        }
      } while (this.again);
    } finally { this.running = false; }
  }
}

export const saySong = (song: { title: string; artist?: string }) => `«${song.title.replace(/[«»]/g, '').replace(/\s*[(\[](?:(?:feat|ft|with)\b[^)\]]*|[^)\]]*\bversion)[)\]]/gi, '').trim() || song.title}»${song.artist ? `, de ${song.artist}` : ''}`;
/** Ask Spotify for one exact song and report only what Windows shows afterwards. */
export async function playInSpotify(song: LikedSong, system: {
  open(uri: string): Promise<void>; sessions(): MediaSession[]; play(session: MediaSession): Promise<unknown>; wait(): Promise<void>;
}): Promise<'playing' | 'ready' | 'unseen'> {
  if (!isSpotifyTrack(song.uri)) return 'unseen';
  await system.open(song.uri);
  let pressed = false, ready = false;
  for (let step = 1; step <= 30; step++) {
    await system.wait();
    const session = system.sessions().find(s => s.platform === 'spotify' && songKey(s.title, s.artist) === song.key);
    ready = Boolean(session);
    if (session?.status === 'playing') return 'playing';
    // A Spotify that was still starting may ignore the first request.
    if (!session && step === 16) await system.open(song.uri);
    if (session && step >= 4 && !pressed) { pressed = true; await system.play(session).catch(() => {}); }
  }
  return ready ? 'ready' : 'unseen';
}
