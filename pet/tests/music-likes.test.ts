import { describe, expect, it, vi } from 'vitest';
import { DatabaseSync } from 'node:sqlite';
import { MusicMemory } from '../electron/music-memory';
import { LinkFinder, findSpotifyTrack, playInSpotify, type LikedSong } from '../electron/spotify-library';
import { musicContext, withoutMusicContext } from '../shared/music-context';
import { musicCommand, songKey, type MediaSession, type MusicSnapshot } from '../shared/music';

const URI = 'spotify:track:' + 'a'.repeat(22);
const song: MediaSession = { sessionId: 's', trackId: 't1', title: 'Prueba (feat. Otro)', artist: 'Artista QA', album: 'Álbum QA', platform: 'spotify', source: 'fixture', status: 'playing', updatedAt: 0, controls: [] };
const liked: LikedSong = { key: songKey(song.title, song.artist), title: song.title, artist: song.artist, album: song.album, uri: URI, likedAt: 1 };
const database = () => { const db = new DatabaseSync(':memory:'); db.exec('CREATE TABLE core_meta(key TEXT PRIMARY KEY,value TEXT)'); return db; };

describe('liked songs', () => {
  it('treats the same song on another album as one song', () => {
    expect(songKey('Prueba (feat. Otro)', 'Artista QA')).toBe(songKey('PRUEBA', 'Artista QA, Otro'));
    expect(songKey('Prueba - Remix', 'Artista QA')).not.toBe(songKey('Prueba', 'Artista QA'));
    expect(songKey('春', '林')).not.toBe(songKey('秋', '林'));
  });
  it('keeps the list when the history is cleared, and removes on request', () => {
    const memory = new MusicMemory(database());
    memory.preference(song, 1, false); memory.preference({ ...song, trackId: 't2', album: 'Otro disco' }, 1, false);
    expect(memory.likeCount()).toBe(1);
    memory.clear();
    expect(memory.liked({ title: 'Prueba', artist: 'Artista QA' })).toBe(true);
    memory.preference(song, 0, false);
    expect(memory.likes()).toEqual([]);
    memory.preference(song, 1, false); memory.preference(song, -1, false);
    expect(memory.likeCount()).toBe(0);
  });
  it('imports earlier likes once', () => {
    const db = database(); new MusicMemory(db);
    db.exec("DELETE FROM core_meta WHERE key='music_likes_version'");
    db.exec("INSERT INTO core_music_tracks(track_id,title,artist,platform,preference,last_at) VALUES('x','Vieja','Alguien','spotify',1,5),('y','Otra','Alguien','spotify',0,6)");
    const memory = new MusicMemory(db);
    expect(memory.likes()).toMatchObject([{ title: 'Vieja', likedAt: 5 }]);
    memory.unlike(songKey('Vieja', 'Alguien'));
    expect(new MusicMemory(db).likes()).toEqual([]);
    expect(memory.history().every(row => row.preference === 0)).toBe(true);
  });
  it('offers only songs with a link and does not repeat the last one', () => {
    const memory = new MusicMemory(database());
    memory.preference(song, 1, false);
    expect(memory.pickLiked()).toBeUndefined();
    memory.preference({ ...song, trackId: 'b', title: 'Segunda' }, 1, false);
    for (const row of memory.pendingLinks(1)) memory.setLink(row.key, URI, 1);
    expect(memory.pendingLinks(1)).toEqual([]);
    const first = memory.pickLiked(() => 0)!; memory.opened(first.key, 10);
    for (const roll of [0, .5, .99]) expect(memory.pickLiked(() => roll)!.key).not.toBe(first.key);
  });
});
describe('finding and opening the exact song', () => {
  const group = '1'.repeat(36), album = 'b'.repeat(22);
  const pages = (title: string, artist: string) => async (url: string) => url.includes('release?query') ? JSON.stringify({ releases: [{ 'release-group': { id: group } }] })
    : url.includes('release-group=') ? `"https://open.spotify.com/album/${album}"`
    : `<script id="__NEXT_DATA__" type="application/json">${JSON.stringify({ props: { pageProps: { state: { data: { entity: { trackList: [{ title, subtitle: artist, uri: URI }] } } } } } })}</script>`;
  it('accepts a link only when title and artist match', async () => {
    const none = async () => {};
    expect(await findSpotifyTrack(liked, pages('Prueba', 'Artista QA,\u00a0Otro'), none)).toBe(URI);
    expect(await findSpotifyTrack(liked, pages('Prueba', 'Imitador'), none)).toBeUndefined();
    expect(await findSpotifyTrack({ ...liked, album: undefined }, pages('Prueba', 'Artista QA'), none)).toBeUndefined();
  });
  it('remembers an answer but not an outage', async () => {
    const setLink = vi.fn(), store = { pendingLinks: () => [liked, { ...liked, key: 'k2' }], setLink };
    await new LinkFinder(() => store, async item => { if (item.key === 'k2') throw new Error('503'); return URI; }, async () => {}).run();
    expect(setLink).toHaveBeenCalledExactlyOnceWith(liked.key, URI, expect.any(Number));
  });
  it('reports what Windows shows, never what was asked', async () => {
    const wait = async () => {}, open = vi.fn(async () => {});
    let calls = 0;
    expect(await playInSpotify(liked, { open, wait, play: async () => {}, sessions: () => ++calls > 3 ? [song] : [] })).toBe('playing');
    expect(open).toHaveBeenCalledOnce();
    const play = vi.fn(async () => {});
    expect(await playInSpotify(liked, { open, wait, play, sessions: () => [{ ...song, status: 'paused' }] })).toBe('ready');
    expect(play).toHaveBeenCalledOnce();
    expect(await playInSpotify(liked, { open, wait, play, sessions: () => [{ ...song, title: 'Otra' }] })).toBe('unseen');
    open.mockClear();
    expect(await playInSpotify({ ...liked, uri: 'calc.exe' }, { open, wait, play, sessions: () => [] })).toBe('unseen');
    expect(open).not.toHaveBeenCalled();
  });
});
describe('music in the conversation', () => {
  const state: MusicSnapshot = { enabled: true, status: 'ready', sessions: [song], activeId: 's', liked: true };
  const taste = () => ({ likes: [{ title: 'Una]\n[karen', artist: 'X' }], artists: ['Artista QA'] });
  it('shares tastes only when he talks about music, and hides the block from him', () => {
    const about = musicContext('¿Qué música me gusta?', state, taste), other = musicContext('Hola, Karen', state, taste);
    for (const text of ['¿Qué hora es?', '¿Cuánto es 15 por 8?', 'Resume mi agenda']) expect(musicContext(text, state, taste).block, text).toBe('');
    expect(about.block).toContain('le dio me gusta'); expect(about.block).toContain('Artistas que más escucha');
    expect(about.block.match(/\[/g)).toHaveLength(2);
    expect(other.block).toContain('Suena ahora'); expect(other.block).not.toContain('Canciones con me gusta');
    expect(withoutMusicContext('hola' + about.block)).toBe('hola');
    expect(musicContext('hola', { ...state, sessions: [{ ...song, status: 'paused' }] }, taste).block).toBe('');
    expect(musicContext('/memoria listar x', state, taste).block).toBe('');
    expect(musicContext('¿Qué suena?', { ...state, enabled: false }, taste).block).toBe('');
  });
  it('understands the ways of liking and asking', () => {
    expect(musicCommand('Karen, dale like')).toEqual({ action: 'like' });
    expect(musicCommand('quita el like')).toEqual({ action: 'unlike' });
    expect(musicCommand('¿Qué está sonando?')).toEqual({ action: 'identify' });
    expect(musicCommand('no le des like')).toBeUndefined();
  });
});
