import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ArrowUp, ArrowUpRight, Check, ClipboardList, Copy, Square, X } from 'lucide-react';
import { canSendMessage } from '../../shared/local-commands';
import { TEXT_HELP, type TextHelp } from '../../shared/text-help';
import { bridge } from '../native';
import { report, useStore } from '../state/store';
import { copyText, Markdown } from '../chat/markdown';
import './quick.css';

export function QuickBar() {
  const messages = useStore(s => s.messages), connection = useStore(s => s.connection), visible = useStore(s => s.surfaceVisible), error = useStore(s => s.error);
  const [text, setText] = useState(''), [copied, setCopied] = useState<{ text: string; total: number }>(), [sending, setSending] = useState(false);
  const [asked, setAsked] = useState<Set<string>>(), [done, setDone] = useState(false);
  const root = useRef<HTMLDivElement>(null), field = useRef<HTMLTextAreaElement>(null);
  const state = useStore(s => s.state), connected = connection.state === 'connected';
  const answer = asked && messages.filter(m => m.role === 'assistant' && !asked.has(m.id)).at(-1);
  const [outcome, setOutcome] = useState('');
  // Entre el envío y la primera palabra también hay una respuesta en curso.
  const pending = messages.some(m => m.pending) || Boolean(asked && !answer && !outcome);
  const ready = copied ? connected && Boolean(text.trim()) : canSendMessage(text, connection.state);
  const hide = () => void bridge.quickBar?.('hide').catch(() => {});

  const busy = useRef(false); busy.current = pending;
  // Cada apertura empieza limpia, salvo que siga llegando una respuesta.
  useEffect(() => {
    if (!visible) { setCopied(undefined); return; }
    if (!busy.current) setAsked(undefined);
    useStore.setState({ error: '' }); field.current?.focus(); field.current?.select();
  }, [visible]);
  useLayoutEffect(() => {
    if (!root.current) return;
    const observer = new ResizeObserver(() => void bridge.quickBar?.('layout', root.current!.offsetHeight + 24).catch(() => {}));
    observer.observe(root.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => { setDone(false); }, [answer?.text]);
  useEffect(() => {
    if (asked && !answer && !sending && (state === 'ERROR' || !connected)) setOutcome('No llegó una respuesta. Revisa la conversación antes de repetir la pregunta.');
  }, [asked, answer, sending, state, connected]);

  const run = async (request: () => Promise<void>) => {
    if (sending || pending) return;
    const before = new Set(useStore.getState().messages.map(m => m.id));
    setSending(true); useStore.setState({ error: '' }); setOutcome(''); setAsked(before);
    try {
      await request(); setText(''); setCopied(undefined);
      // Las órdenes locales, como pausar la música, terminan sin mensaje.
      if (!useStore.getState().messages.some(m => !before.has(m.id))) setOutcome('Hecho.');
    }
    catch (failure) { setAsked(undefined); report(failure); }
    finally { setSending(false); field.current?.focus(); }
  };
  const submit = () => { if (ready) void run(() => copied ? bridge.askAboutText!(text, copied.text) : bridge.send(text)); };
  const useCopied = async () => {
    try {
      const value = await bridge.readCopiedText!();
      if (!value.text) throw new Error('No hay texto copiado. Copia algo con Ctrl+C y vuelve a intentarlo.');
      useStore.setState({ error: '' }); setAsked(undefined); setCopied(value); field.current?.focus();
    } catch (failure) { report(failure); }
  };
  return <div className="quick-shell" onKeyDown={event => { if (event.key === 'Escape') hide(); }}>
    <div className="quick-bar" ref={root}>
      <form onSubmit={event => { event.preventDefault(); submit(); }}>
        <textarea ref={field} rows={1} autoFocus aria-label="Pregunta rápida para Karen" maxLength={copied ? 2000 : 16000} value={text}
          placeholder={copied ? 'Pregunta algo sobre el texto…' : connected ? 'Pregúntale a Karen o pídele un recordatorio…' : 'Sin conexión. Puedes crear recordatorios.'}
          onChange={event => setText(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(); } }}/>
        {pending ? <button type="button" className="quick-send" aria-label="Detener respuesta" title="Detener" onClick={() => { if (!answer) setOutcome('Respuesta detenida.'); void bridge.abort().catch(report); }}><Square size={14}/></button>
          : <button className="quick-send" aria-label="Enviar" disabled={!ready || sending}><ArrowUp size={18}/></button>}
      </form>
      {copied && <div className="quick-copied"><p>{copied.text.slice(0, 280)}{copied.text.length > 280 ? '…' : ''}</p>
        {copied.total > copied.text.length && <small>El texto es largo: se usarán los primeros {copied.text.length.toLocaleString('es')} de {copied.total.toLocaleString('es')} caracteres.</small>}
        <div>{(Object.keys(TEXT_HELP) as TextHelp[]).map(key => <button key={key} disabled={!connected || sending || pending} onClick={() => void run(() => bridge.askAboutText!(key, copied.text))}>{TEXT_HELP[key].label}</button>)}
          <button className="quick-plain" onClick={() => setCopied(undefined)}><X size={13}/>Quitar texto</button></div></div>}
      {error && <p className="quick-error" role="alert">{error}</p>}
      {asked && !error && <div className="quick-answer message" aria-live="polite" aria-busy={pending}>
        {answer?.text ? <Markdown text={answer.text}/> : <p className="quick-waiting">{outcome || 'Karen está pensando…'}</p>}</div>}
      <footer>
        {!copied && <button className="quick-plain" onClick={() => void useCopied()}><ClipboardList size={14}/>Usar texto copiado</button>}
        {answer?.text && !answer.pending && <button className="quick-plain" onClick={() => void copyText(answer.text).then(() => setDone(true)).catch(report)}>{done ? <Check size={14}/> : <Copy size={14}/>}{done ? 'Copiado' : 'Copiar respuesta'}</button>}
        <button className="quick-plain" onClick={() => { void bridge.openSettings('Conversación').catch(report); hide(); }}><ArrowUpRight size={14}/>Abrir conversación</button>
        <span>Esc para cerrar</span>
      </footer>
    </div>
  </div>;
}
