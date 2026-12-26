import { songKey, suggestionReply, type MediaSession } from '../shared/music.js';
import { chooseComment, commentLines } from '../shared/music-comments.js';
import { findLink, readCatalog, recommendSong, songFacts, type CatalogSong, type ReadJson } from './music-catalog.js';
import { saySong, type LikedSong } from './spotify-library.js';
import type { MusicMemory } from './music-memory.js';

const OFFER_MS = 10 * 60_000;
const within = <T>(work: Promise<T>, ms: number) => Promise.race([work, new Promise<undefined>(resolve => setTimeout(resolve, ms))]);

/** Recommends songs that exist and comments on the one that plays. */
export class MusicGuide {
  private offer?: { song: CatalogSong; at: number; link: Promise<string | undefined>; again: () => Promise<string> };
  private recent: string[] = [];
  constructor(private options: {
    store: () => MusicMemory | undefined; find: (song: LikedSong) => Promise<string | undefined>;
    play: (song: LikedSong) => Promise<'playing' | 'ready' | 'unseen'>; search: (words: string) => Promise<unknown>;
    read?: ReadJson; random?: () => number; now?: () => number;
  }) {}
  private now() { return (this.options.now ?? Date.now)(); }
  private async pick(near: { artist: string; same?: boolean } | undefined): Promise<CatalogSong | undefined> {
    const store = this.options.store(); if (!store) return;
    const read = this.options.read ?? readCatalog, song = await recommendSong(store.picks(), near, read, this.options.random);
    if (!song) return;
    store.suggested(song, this.now());
    this.offer = { song, at: this.now(), link: findLink(song, this.options.find, read).catch(() => undefined),
      again: () => this.recommend(near, undefined) };
    return song;
  }
  async recommend(near: { artist?: string; same?: boolean } | undefined, playing: string | undefined): Promise<string> {
    const artist = near ? near.artist ?? playing : undefined;
    if (near && !artist) return 'Ahora no suena nada. Dime un artista, o pídeme una canción sin más.';
    if (!this.options.store()) return 'Para recomendarte música necesito tu historial, y ahora no está disponible.';
    let song: CatalogSong | undefined;
    try { song = await this.pick(artist ? { artist, same: near?.same } : undefined); }
    catch { return 'El catálogo de música no responde ahora. Prueba en un rato.'; }
    if (!song) return artist ? `No encontré una canción nueva buscando «${artist}». Dime otro artista, o pídeme una sin más.`
      : 'No encontré una canción nueva para ti. Dale al corazón a algunas y tendré de dónde partir.';
    return `Prueba ${saySong(song)}.${song.because ? ` Te la digo porque ${song.because}.` : ''} Si la quieres, di «ponla».`;
  }
  /** "Ponla" and "otra" belong to a recent recommendation; otherwise they are ordinary words. */
  reply(text: string): (() => Promise<string>) | undefined {
    const wanted = suggestionReply(text), offer = this.offer;
    if (!wanted || !offer || this.now() - offer.at > OFFER_MS) return;
    if (wanted === 'another') return offer.again;
    return async () => {
      const uri = await within(offer.link, 15000);
      if (uri) {
        const result = await this.options.play({ ...offer.song, uri, likedAt: 0 }).catch(() => 'unseen' as const);
        if (result === 'playing') { this.offer = undefined; return `Suena ${saySong(offer.song)}.`; }
        if (result === 'ready') return `Te dejé lista ${saySong(offer.song)}. Dale a reproducir.`;
        return `Le pedí a Spotify ${saySong(offer.song)}, pero no veo que suene.`;
      }
      try { await this.options.search(`${offer.song.title} ${offer.song.artist}`); return `No encontré el enlace exacto. Le pedí a Spotify que buscara ${saySong(offer.song)}.`; }
      catch { return `No pude abrir ${saySong(offer.song)} en Spotify.`; }
    };
  }
  async remark(song: MediaSession): Promise<string | undefined> {
    const store = this.options.store(); if (!store) return;
    const mine = store.listening(song), read = this.options.read ?? readCatalog, random = this.options.random ?? Math.random;
    // Now and then the remark is a suggestion, never twice in a row.
    if (song.artist && !this.recent.slice(-3).includes('suggest-0') && random() < .2) {
      const other = await within(this.pick({ artist: song.artist }).catch(() => undefined), 6000);
      if (other && other.key !== songKey(song.title, song.artist)) return this.keep(['suggest-0', `Si te gusta esta, prueba ${saySong(other)}. Di «ponla» y la pongo.`]);
    }
    const facts = await within(songFacts(song, read).catch(() => undefined), 5000);
    return this.keep(chooseComment(commentLines(song, mine, facts, new Date(this.now())), this.recent, random));
  }
  private keep(line: [string, string] | undefined) {
    if (!line) return;
    this.recent = [...this.recent, line[0]].slice(-12); return line[1];
  }
}
