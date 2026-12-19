/** A partial is disposable. Only transcription of the closed capture is sent. */
export class DictationPreview {
  private pending?: Promise<void>;
  private requestedAt = 0;
  private active = true;
  private readonly controller = new AbortController();
  text = '';

  update(now: number, transcribe: (signal: AbortSignal) => Promise<string>, show: (text: string) => void) {
    if (!this.active || this.pending || now - this.requestedAt < 2400) return;
    this.requestedAt = now;
    this.pending = transcribe(this.controller.signal).then(text => {
      if (!this.active || !text) return;
      this.text = text.trim();
      show(this.text);
    }).catch(() => {
      // Incomplete media containers may be undecodable until the final chunk.
    }).finally(() => { this.pending = undefined; });
  }

  cancel() { this.active = false; this.controller.abort(); }

  async stop(cancelTranscription: () => Promise<unknown>) {
    this.cancel();
    if (!this.pending) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      const timedOut = await Promise.race([
        this.pending.then(() => false),
        new Promise<boolean>(resolve => { timer = setTimeout(() => resolve(true), 300); }),
      ]);
      if (timedOut) await cancelTranscription();
    } finally { clearTimeout(timer); }
  }
}

export function turnSilence(text: string) {
  if (/\b(?:y|o|pero|porque|para|que|de|del|con|sin)\s*[,.…]*$/iu.test(text)) return 1650;
  if (/[.!?]$/.test(text)) return 950;
  return 1200;
}
