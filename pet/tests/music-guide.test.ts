import { describe, expect, it, vi } from 'vitest';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { MusicMemory } from '../electron/music-memory';
import { MusicGuide } from '../electron/music-guide';
import { songFacts } from '../electron/music-catalog';
import { chooseComment, commentLines } from '../shared/music-comments';
import { musicCommand, songKey, suggestionReply, type MediaSession } from '../shared/music';

const URI = 'spotify:track:' + 'a'.repeat(22);
const song: MediaSession = { sessionId: 's', trackId: 't', title: 'Una', artist: 'Base', album: 'Disco', platform: 'spotify', source: 'x', status: 'playing', updatedAt: 0, controls: [] };
const store = () => { const db = new DatabaseSync(':memory:'); db.exec('CREATE TABLE core_meta(key TEXT PRIMARY KEY,value TEXT)'); return new MusicMemory(db); };
const track = (id: number, title: string, artist: string, album = 'Otro disco') => ({ id, title, artist: { name: artist }, album: { title: album } });
const read = async (path: string): Promise<any> => {
  if (path.startsWith('/search/artist')) { const q = new URLSearchParams(path.split('?')[1]).get('q')!; return { data: /base/i.test(q) ? [{ id: 9, name: 'Imitador de Base' }, { id: 1, name: 'Base' }] : [] }; }
  if (path.startsWith('/artist/1/related')) return { data: [{ id: 2, name: 'Vecino' }] };
  if (path.startsWith('/artist/2/top')) return { data: [track(20, 'Nueva (Live)', 'Vecino'), track(21, 'Nueva', 'Vecino'), track(22, 'Ajena', 'Otro')] };
  if (path.startsWith('/artist/1/top')) return { data: [track(10, 'Una', 'Base'), track(11, 'Dos', 'Base')] };
  if (path.startsWith('/search?')) return { data: [track(21, 'Nueva', 'Vecino'), track(10, 'Una', 'Base', 'Disco')] };
  if (path === '/track/10') return { release_date: '2016-05-01', isrc: 'USUM71600001', track_position: 1, album: { id: 5 }, contributors: [{ name: 'Base' }, { name: 'Invitada' }] };
  if (path === '/album/5') return { nb_tracks: 12 };
  throw new Error(path);
};
const guide = (memory: MusicMemory, extra = {}) => new MusicGuide({ store: () => memory, read, random: () => .99, find: async () => URI, play: async () => 'playing', search: async () => {}, ...extra });

describe('recommendations', () => {
  it('offers a real unheard song once, and never a live version or a namesake', async () => {
    const memory = store(); memory.preference(song, 1, false);
    const text = await guide(memory).recommend({}, 'Base');
    expect(text).toContain('«Nueva», de Vecino'); expect(text).not.toContain('Live');
    expect(await guide(memory).recommend({}, 'Base')).toContain('No encontré');
    expect(await guide(memory).recommend({ artist: 'base', same: true }, undefined)).toContain('«Dos», de Base');
    expect(await guide(memory).recommend({ artist: 'rock' }, undefined)).toContain('«rock»');
  });
  it('says so when the catalogue is down or nothing plays', async () => {
    const memory = store(); memory.preference(song, 1, false);
    expect(await guide(memory, { read: async () => { throw new Error('x'); } }).recommend(undefined, undefined)).toContain('no responde');
    expect(await guide(memory).recommend({}, undefined)).toContain('no suena nada');
  });
  it('plays it on request, only after offering it and for ten minutes', async () => {
    const memory = store(); memory.preference(song, 1, false);
    let now = 1000; const play = vi.fn(async () => 'playing' as const), g = guide(memory, { play, now: () => now });
    expect(g.reply('ponla')).toBeUndefined();
    await g.recommend({}, 'Base'); now += 11 * 60000; expect(g.reply('ponla')).toBeUndefined();
    now -= 11 * 60000; expect(g.reply('¿qué hora es?')).toBeUndefined();
    expect(await g.reply('Karen, ponla.')!()).toBe('Suena «Nueva», de Vecino.');
    expect(play).toHaveBeenCalledWith(expect.objectContaining({ uri: URI }));
  });
  it('opens a search instead of claiming a song without a link', async () => {
    const memory = store(); memory.preference(song, 1, false);
    const search = vi.fn(async () => {}), play = vi.fn(), g = guide(memory, { search, play, find: async () => undefined });
    await g.recommend({}, 'Base');
    expect(await g.reply('sí, ponla')!()).toContain('No encontré el enlace');
    expect(search).toHaveBeenCalledWith('Nueva Vecino'); expect(play).not.toHaveBeenCalled();
  });
  it('understands requests and leaves other recommendations to the model', () => {
    for (const text of ['Karen, recomiéndame una canción', '¿Qué canción me recomiendas?', '¿me puedes recomendar música?', 'recomiéndame algo para escuchar', 'quiero que me recomiendes una canción', 'Recomiéndame canciones, por favor', 'recomiéndame otra canción'])
      expect(musicCommand(text), text).toEqual({ action: 'recommend' });
    expect(musicCommand('recomiéndame una canción de Drake')).toEqual({ action: 'recommend', near: { artist: 'drake', same: true } });
    expect(musicCommand('recomiéndame algo parecido a esta canción')).toEqual({ action: 'recommend', near: {} });
    expect(musicCommand('Recomiéndame música parecida a Travis Scott')).toEqual({ action: 'recommend', near: { artist: 'travis scott' } });
    for (const text of ['recomiéndame una serie', 'recomiéndame algo de comer', 'recomiéndame algo', 'le recomendé una canción a Ana', 'recomiéndame una película parecida a esta']) expect(musicCommand(text), text).toBeUndefined();
    expect(suggestionReply('otra')).toBe('another'); expect(suggestionReply('ponla en mi agenda')).toBeUndefined();
  });
});
describe('remarks', () => {
  const none = { liked: false, minutes: 3, artistMinutes: 5, firstTime: false };
  it('states only what is known', () => {
    expect(commentLines(song, none, undefined)).toEqual([]);
    const lines = commentLines(song, { ...none, liked: true, artistRank: 1, artistMinutes: 125 }, { year: 2016, guests: [] }, new Date('2026-06-01')).map(line => line[1]).join('\n');
    expect(lines).toContain('unas 2 horas'); expect(lines).toContain('2016'); expect(lines).not.toMatch(/undefined|NaN|«»/);
  });
  it('does not repeat a kind of remark', () => {
    const lines = commentLines(song, { ...none, liked: true, artistRank: 1 }, { year: 2016, guests: ['Invitada'] }), recent: string[] = [];
    for (let i = 0; i < 4; i++) recent.push(chooseComment(lines, recent, () => 0)![0]);
    expect(new Set(recent.map(id => id.split('-')[0])).size).toBe(4);
  });
  it('drops doubtful years', async () => {
    expect(await songFacts(song, read)).toMatchObject({ year: 2016, position: 1, tracks: 12, guests: ['Invitada'] });
    expect((await songFacts({ ...song, title: 'Una', album: 'Disco' }, async path => path === '/track/10' ? { ...(await read(path)), isrc: 'USUM70500001' } : read(path)))?.year).toBeUndefined();
  });
  it('speaks from his own numbers and never repeats a suggestion as a remark twice', async () => {
    const memory = store(); memory.observe(song, 'p', 1, 900, false); memory.preference(song, 1, false);
    expect(memory.listening({ title: 'UNA (feat. X)', artist: 'Base' })).toMatchObject({ liked: true, minutes: 15, artistRank: 1, firstTime: false });
    const first = { title: 'Otra', artist: 'Base' }, played = { ...song, ...first, trackId: 'o' };
    memory.observe(played, 'q', 1_000_000, 50, false);
    expect(memory.listening(first, 1_050_000).firstTime).toBe(true); expect(memory.listening(first, 9_000_000).firstTime).toBe(false);
    const g = guide(memory, { random: () => .1 });
    expect(await g.remark(song)).toContain('Di «ponla»');
    expect(await g.remark(song)).not.toContain('Di «ponla»');
  });
});
it('ignores a microphone mark left by a program that is closed', () => {
  expect(readFileSync('native/music/MusicBridge.cs', 'utf8')).toContain('if (Running(child) &&');
});
