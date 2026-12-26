import { readFileSync } from 'node:fs';
import type { DatabaseSync } from 'node:sqlite';
import type { ListeningFacts } from '../shared/music-comments.js';
import { songKey, type MediaSession, type MusicHistoryRow, type MusicLike } from '../shared/music.js';

/** Uses the existing Core connection; listening never becomes a user preference. */
export class MusicMemory {
  constructor(private db: DatabaseSync) {
    const version = db.prepare("SELECT value FROM core_meta WHERE key='music_version'").get() as { value: string } | undefined;
    if (version && version.value !== '1') throw new Error('Memoria musical incompatible.');
    db.exec(readFileSync(new URL('../shared/music-schema.sql', import.meta.url), 'utf8'));
    if (!db.prepare("SELECT 1 FROM core_meta WHERE key='music_likes_version'").get()) this.importLikes();
  }
  /** Likes given before they had a list of their own. */
  private importLikes() {
    this.db.exec('BEGIN IMMEDIATE');
    try {
      const rows = this.db.prepare('SELECT title,artist,album,platform,last_at FROM core_music_tracks WHERE preference=1 ORDER BY last_at').all() as { title: string; artist?: string; album?: string; platform: string; last_at: number }[];
      for (const row of rows) this.addLike(row, row.last_at);
      this.db.prepare("INSERT OR IGNORE INTO core_meta(key,value) VALUES('music_likes_version','1')").run();
      this.db.exec('COMMIT');
    } catch (error) { this.db.exec('ROLLBACK'); throw error; }
  }
  private addLike(song: { title: string; artist?: string | null; album?: string | null; platform: string }, at: number) {
    this.db.prepare('INSERT OR IGNORE INTO core_music_likes(song_key,title,artist,album,platform,liked_at) VALUES(?,?,?,?,?,?)')
      .run(songKey(song.title, song.artist ?? undefined), song.title, song.artist ?? null, song.album ?? null, song.platform, at);
  }
  liked(song: { title: string; artist?: string }) { return Boolean(this.db.prepare('SELECT 1 FROM core_music_likes WHERE song_key=?').get(songKey(song.title, song.artist))); }
  likeCount() { return (this.db.prepare('SELECT COUNT(*) AS n FROM core_music_likes').get() as { n: number }).n; }
  likes(): MusicLike[] {
    return this.db.prepare(`SELECT song_key AS key,title,artist,album,spotify_uri AS uri,liked_at AS likedAt
      FROM core_music_likes ORDER BY liked_at DESC LIMIT 1000`).all() as unknown as MusicLike[];
  }
  unlike(key: string) {
    this.db.prepare('DELETE FROM core_music_likes WHERE song_key=?').run(key);
    const rows = this.db.prepare('SELECT track_id,title,artist FROM core_music_tracks WHERE preference=1').all() as { track_id: string; title: string; artist?: string }[];
    for (const row of rows) if (songKey(row.title, row.artist) === key) this.db.prepare('UPDATE core_music_tracks SET preference=0 WHERE track_id=?').run(row.track_id);
  }
  /** Songs whose Spotify link is unknown. One that was not found is tried again after a week. */
  pendingLinks(now: number): MusicLike[] {
    return this.db.prepare(`SELECT song_key AS key,title,artist,album,liked_at AS likedAt FROM core_music_likes
      WHERE spotify_uri IS NULL AND platform='spotify' AND (checked_at IS NULL OR checked_at<?) ORDER BY liked_at DESC LIMIT 100`).all(now - 7 * 86400000) as unknown as MusicLike[];
  }
  setLink(key: string, uri: string | undefined, now: number) {
    this.db.prepare('UPDATE core_music_likes SET spotify_uri=?,checked_at=? WHERE song_key=?').run(uri ?? null, now, key);
  }
  /** One liked song that can be opened, never the same one twice in a row. */
  pickLiked(random = Math.random): MusicLike | undefined {
    const rows = this.db.prepare(`SELECT song_key AS key,title,artist,album,spotify_uri AS uri,liked_at AS likedAt
      FROM core_music_likes WHERE spotify_uri IS NOT NULL ORDER BY COALESCE(opened_at,0) DESC,song_key`).all() as unknown as MusicLike[];
    const choices = rows.length > 1 ? rows.slice(1) : rows;
    return choices[Math.min(choices.length - 1, Math.floor(random() * choices.length))];
  }
  opened(key: string, at: number) { this.db.prepare('UPDATE core_music_likes SET opened_at=? WHERE song_key=?').run(at, key); }
  taste() {
    const artists = this.db.prepare(`SELECT artist FROM core_music_tracks WHERE artist IS NOT NULL AND artist<>''
      GROUP BY artist HAVING SUM(seconds)>=300 ORDER BY SUM(seconds) DESC LIMIT 8`).all() as { artist: string }[];
    return { likes: this.likes().slice(0, 10), artists: artists.map(row => row.artist) };
  }
  private artistTotals() {
    return this.db.prepare(`SELECT artist,SUM(seconds) AS seconds FROM core_music_tracks WHERE artist IS NOT NULL AND artist<>''
      GROUP BY artist ORDER BY SUM(seconds) DESC`).all() as { artist: string; seconds: number }[];
  }
  /** His own numbers for one song, across the albums it appears on. */
  listening(song: { title: string; artist?: string }, now = Date.now()): ListeningFacts {
    const key = songKey(song.title, song.artist), totals = this.artistTotals();
    const rows = (this.db.prepare('SELECT track_id AS id,title,artist,seconds FROM core_music_tracks WHERE artist IS ?').all(song.artist ?? null) as { id: string; title: string; artist?: string; seconds: number }[])
      .filter(row => songKey(row.title, row.artist) === key);
    const seconds = rows.reduce((sum, row) => sum + row.seconds, 0), place = totals.findIndex(row => row.artist === song.artist);
    const earlier = this.db.prepare('SELECT 1 FROM core_music_plays WHERE track_id=? AND started_at<? AND listened>=10 LIMIT 1');
    return { liked: this.liked(song), minutes: Math.floor(seconds / 60), firstTime: seconds < 120 && !rows.some(row => earlier.get(row.id, now - 180_000)),
      artistMinutes: place < 0 ? 0 : Math.floor(totals[place].seconds / 60), artistRank: place < 0 ? undefined : place + 1 };
  }
  /** Whom to start from when recommending, and what not to offer again. */
  picks() {
    const known = new Set((this.db.prepare(`SELECT title,artist FROM core_music_tracks WHERE seconds>=30 OR preference<>0`).all() as { title: string; artist?: string }[]).map(row => songKey(row.title, row.artist)));
    for (const row of this.likes()) known.add(row.key);
    for (const row of this.db.prepare('SELECT song_key FROM core_music_suggestions').all() as { song_key: string }[]) known.add(row.song_key);
    return { favorites: [...new Set(this.likes().flatMap(row => row.artist ? [row.artist] : []))],
      frequent: this.artistTotals().filter(row => row.seconds >= 300).slice(0, 10).map(row => row.artist), known };
  }
  suggested(song: { key: string; title: string; artist: string }, at: number) {
    this.db.prepare('INSERT OR REPLACE INTO core_music_suggestions(song_key,title,artist,offered_at) VALUES(?,?,?,?)').run(song.key, song.title, song.artist, at);
    this.db.prepare('DELETE FROM core_music_suggestions WHERE song_key IN (SELECT song_key FROM core_music_suggestions ORDER BY offered_at DESC LIMIT -1 OFFSET 1000)').run();
  }
  observe(session: MediaSession, playId: string, at: number, seconds: number, skipped: boolean) {
    if (!Number.isFinite(seconds) || seconds < 0 || seconds > 86400) throw new Error('Duración escuchada inválida.');
    this.db.exec('BEGIN IMMEDIATE');
    try {
      this.track(session, at);
      const previous = this.db.prepare('SELECT listened,skipped FROM core_music_plays WHERE play_id=? AND track_id=?').get(playId, session.trackId) as { listened: number; skipped: number } | undefined;
      const delta = Math.max(0, seconds - (previous?.listened ?? 0));
      const old = this.db.prepare('SELECT plays FROM core_music_tracks WHERE track_id=?').get(session.trackId) as { plays: number };
      this.db.prepare(`INSERT INTO core_music_plays(play_id,track_id,started_at,listened,skipped) VALUES(?,?,?,?,?)
        ON CONFLICT(play_id) DO UPDATE SET listened=MAX(listened,excluded.listened),skipped=MAX(skipped,excluded.skipped)`)
        .run(playId, session.trackId, at, seconds, skipped ? 1 : 0);
      this.db.prepare(`UPDATE core_music_tracks SET seconds=seconds+?,plays=plays+?,repeats=repeats+?,skips=skips+?,last_at=? WHERE track_id=?`)
        .run(delta, previous ? 0 : 1, !previous && old.plays > 0 ? 1 : 0, skipped && !previous?.skipped ? 1 : 0, at, session.trackId);
      this.db.prepare('DELETE FROM core_music_plays WHERE play_id IN (SELECT play_id FROM core_music_plays ORDER BY started_at DESC LIMIT -1 OFFSET 10000)').run();
      this.db.exec('COMMIT');
    } catch (error) { this.db.exec('ROLLBACK'); throw error; }
  }
  private track(s: MediaSession, at: number) {
    this.db.prepare(`INSERT INTO core_music_tracks(track_id,title,artist,album,platform,last_at) VALUES(?,?,?,?,?,?)
      ON CONFLICT(track_id) DO UPDATE SET title=excluded.title,artist=excluded.artist,album=excluded.album,last_at=excluded.last_at`)
      .run(s.trackId, s.title, s.artist ?? null, s.album ?? null, s.platform ?? s.source, at);
  }
  preference(s: MediaSession, preference: -1 | 0 | 1 | undefined, remember: boolean) {
    this.track(s, Date.now());
    this.db.prepare('UPDATE core_music_tracks SET preference=COALESCE(?,preference),remembered=MAX(remembered,?) WHERE track_id=?').run(preference ?? null, remember ? 1 : 0, s.trackId);
    if (preference === 1) this.addLike({ ...s, platform: s.platform ?? s.source }, Date.now());
    else if (preference !== undefined) this.unlike(songKey(s.title, s.artist));
  }
  history(): MusicHistoryRow[] {
    return this.db.prepare(`SELECT track_id AS trackId,title,artist,album,platform,plays,seconds,repeats,skips,preference,last_at AS lastAt
      FROM core_music_tracks ORDER BY last_at DESC LIMIT 200`).all() as unknown as MusicHistoryRow[];
  }
  summary() {
    const rows = this.history();
    const tracks = '# Preferencias musicales de Karen\n\nDatos locales reportados; escuchar no implica preferencia.\n\n' + rows.slice(0, 30).map(r => {
      const clean = (v: string) => v.replace(/[\r\n\[\]<>#`]/g, ' ').slice(0, 150);
      return `- ${clean(r.title)}${r.artist ? ' — ' + clean(r.artist) : ''}: ${r.plays} reproducciones, ${Math.round(r.seconds)} s; preferencia explícita: ${r.preference === 1 ? 'me gusta' : r.preference === -1 ? 'no me gusta' : 'sin indicar'}.`;
    }).join('\n');
    const artists = this.db.prepare(`SELECT artist,SUM(plays) AS plays,SUM(seconds) AS seconds FROM core_music_tracks
      WHERE artist IS NOT NULL AND artist<>'' GROUP BY artist ORDER BY seconds DESC LIMIT 10`).all() as { artist: string; plays: number; seconds: number }[];
    return tracks + '\n\n## Patrones observados\n\nFrecuencia acumulada, sin inferir gustos ni emociones:\n\n' + artists.map(a =>
      `- ${a.artist.replace(/[\r\n\[\]<>#`]/g, ' ').slice(0,150)}: ${a.plays} reproducciones y ${Math.round(a.seconds)} s estimados.`).join('\n');
  }
  /** Listening history only: his liked songs are a list he made, and they stay. */
  clear() { this.db.exec('BEGIN IMMEDIATE; DELETE FROM core_music_plays; DELETE FROM core_music_tracks; COMMIT;'); }
}
