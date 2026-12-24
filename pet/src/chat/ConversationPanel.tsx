import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { ArrowDown, ArrowUp, ChevronRight, Mic, Search, Square, X } from 'lucide-react';
import { canSendMessage } from '../../shared/local-commands';
import { bridge } from '../native';
import { report, useStore } from '../state/store';
import { Notice } from '../InitiativePanel';
import { ScreenActionApproval } from '../ScreenActionApproval';
import { ModelPicker } from '../ModelPicker';
import { MessageBubble } from './MessageBubble';
import { fold } from '../../shared/fold';
import './chat.css';

const commands = [
  { label: 'Mis tareas', text: '/tareas' },
  { label: 'Mi historial', text: '/historial' },
  { label: 'Mi memoria', text: '/memoria' },
  { label: 'Mis recordatorios', text: 'mis recordatorios' },
];

export function ConversationPanel({ logo, status }: { logo: ReactNode; status: ReactNode }) {
  const messages = useStore(s => s.messages), connection = useStore(s => s.connection), settings = useStore(s => s.settings),
    capture = useStore(s => s.capture), wakeStatus = useStore(s => s.wakeStatus), native = useStore(s => s.native),
    initiative = useStore(s => s.initiative), draft = useStore(s => s.conversationDraft), text = useStore(s => s.chatDraft);
  const [sending, setSending] = useState(false), [visibleCount, setVisibleCount] = useState(40), [away, setAway] = useState(false);
  const editor = useRef<HTMLTextAreaElement>(null), viewport = useRef<HTMLDivElement>(null);
  const follow = useRef(true), anchor = useRef<number | undefined>(undefined);
  const pending = messages.some(m => m.pending), latest = initiative?.notices.filter(n => !n.dismissed).at(-1);
  const [searching, setSearching] = useState(false), [query, setQuery] = useState(''), [located, setLocated] = useState<string>();
  const needle = searching ? fold(query.normalize('NFC').trim()) : '';
  const found = needle ? messages.filter(m => fold(m.text.normalize('NFC')).includes(needle)) : [];
  const closeSearch = () => { setSearching(false); setQuery(''); };
  const locate = (id: string) => { follow.current = false; setAway(true); setVisibleCount(messages.length); closeSearch(); setLocated(id); };
  useEffect(() => {
    if (!located) return;
    const node = viewport.current?.querySelector<HTMLElement>(`[data-message="${CSS.escape(located)}"]`);
    node?.scrollIntoView({ block: 'center' }); node?.focus({ preventScroll: true }); node?.classList.add('located');
    const timer = setTimeout(() => setLocated(undefined), 2500);
    return () => { clearTimeout(timer); node?.classList.remove('located'); };
  }, [located]);
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'f') { event.preventDefault(); setSearching(true); } };
    document.addEventListener('keydown', shortcut);
    return () => document.removeEventListener('keydown', shortcut);
  }, []);
  const setText = (value: string) => useStore.setState({ chatDraft: value });
  useEffect(() => {
    if (draft) { useStore.setState({ chatDraft: draft, conversationDraft: '' }); editor.current?.focus(); }
  }, [draft]);
  useLayoutEffect(() => { if (needle && viewport.current) viewport.current.scrollTop = 0; }, [needle]);
  useLayoutEffect(() => {
    const view = viewport.current;
    if (!view || needle) return;
    if (anchor.current !== undefined) { view.scrollTop += view.scrollHeight - anchor.current; anchor.current = undefined; }
    else if (follow.current) view.scrollTop = view.scrollHeight;
  }, [messages, visibleCount, needle]);
  const fill = (value: string) => { setText(value); editor.current?.focus(); };
  const send = async () => {
    if (!canSendMessage(text, connection.state) || sending || pending) return;
    const message = text;
    setSending(true);
    try {
      await bridge.send(message);
      if (useStore.getState().chatDraft === message) setText('');
      follow.current = true; setAway(false);
      const view = viewport.current; if (view) view.scrollTop = view.scrollHeight;
    } catch (error) { report(error); }
    finally { setSending(false); }
  };
  return <section className="conversation" data-has-suggestion={Boolean(latest)}>
    <div className="conversation-heading">
      <div className="companion-identity">{logo}<div><h2>Karen</h2><span>{capture.phase === 'recording' ? 'Te estoy escuchando' : capture.phase === 'speaking' ? 'Hablando contigo' : capture.phase === 'preparing' ? 'Preparando la voz' : pending ? 'Pensando tu respuesta' : 'Tu asistente personal'}</span></div></div>
      <div className="conversation-tools"><button className="icon-button" aria-label="Buscar en la conversación" title="Buscar · Ctrl+F" aria-expanded={searching} onClick={() => searching ? closeSearch() : setSearching(true)}><Search size={16}/></button>
      <button className="voice-pill" onClick={() => useStore.setState({ tab: 'Voz' })}><i className={wakeStatus === 'listening' ? 'listening' : ''}/>{wakeStatus === 'listening' ? 'Escucha activada' : settings.voiceEnabled ? 'Voz activada' : 'Voz silenciada'}</button></div>
    </div>
    {searching && <div className="message-search" role="search"><input autoFocus type="search" aria-label="Buscar mensajes" placeholder="Buscar en los mensajes cargados" value={query} onChange={event => setQuery(event.target.value)} onKeyDown={event => { if (event.key === 'Escape') closeSearch(); }}/><span aria-live="polite">{needle ? found.length === 1 ? '1 mensaje' : `${found.length} mensajes` : ''}</span><button className="icon-button" aria-label="Cerrar búsqueda" onClick={closeSearch}><X size={15}/></button></div>}
    {latest && <Notice notice={latest}/>}<ScreenActionApproval/>
    <details className="conversation-model"><summary><span>{status}</span><span>Modelo y conexión</span></summary><ModelPicker/></details>
    <div ref={viewport} className="messages" role="log" aria-label="Conversación con Karen" onScroll={event => {
      if (needle) return;
      const view = event.currentTarget; follow.current = view.scrollHeight - view.scrollTop - view.clientHeight < 70;
      setAway(!follow.current);
    }}>
      {needle ? found.length ? found.map(message => <MessageBubble key={message.id} message={message} query={query} onLocate={locate}/>) : <p className="message-placeholder">No hay coincidencias en los mensajes cargados. Con /historial puedes consultar conversaciones guardadas.</p> : <>
      {messages.length > visibleCount && <button className="load-messages" onClick={() => { anchor.current = viewport.current?.scrollHeight; setVisibleCount(n => n + 40); }}>Ver mensajes anteriores</button>}
      {!messages.length ? <div className="empty-chat">
        <div className="empty-symbol">{logo}</div><span className="eyebrow">UN ESPACIO PARA PENSAR JUNTOS</span><h3>¿Qué hacemos hoy?</h3>
        <p>{connection.state === 'connected' ? 'Escribe una idea, una pregunta o una tarea. Empezamos por ahí.' : 'Puedes consultar tus datos Core. Para conversar, conecta tu Gateway de OpenClaw.'}</p>
        {connection.state !== 'connected' && <button className="text-button" onClick={() => useStore.setState({ tab: 'OpenClaw' })}>Revisar conexión<ChevronRight size={15}/></button>}
        <div className="chat-starters" aria-label="Comenzar conversación">{commands.slice(0, 2).map(item => <button key={item.text} onClick={() => fill(item.text)}>{item.label}<ChevronRight size={14}/></button>)}<button onClick={() => useStore.setState({ tab: 'Iniciativa' })}>Sugerencias de Karen<ChevronRight size={14}/></button></div>
      </div> : messages.slice(-visibleCount).map(message => <MessageBubble key={message.id} message={message}/>)}</>}
    </div>
    {away && !needle && <button className="jump-latest" onClick={() => { follow.current = true; setAway(false); if (viewport.current) viewport.current.scrollTop = viewport.current.scrollHeight; }}><ArrowDown size={14}/>Volver al final</button>}
    <form className="composer" onSubmit={event => { event.preventDefault(); void send(); }}>
      <label className="sr-only" htmlFor="message">Mensaje para Karen</label>
      <textarea id="message" ref={editor} rows={2} maxLength={16000} value={text}
        placeholder={connection.state === 'connected' ? 'Habla con Karen…' : 'Consulta /tareas, /historial o /memoria…'}
        onChange={event => setText(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send(); }
        }}/>
      <div className="composer-actions">
        <button type="button" className="icon-button" aria-label="Capturar voz" title="Iniciar o terminar captura de voz" disabled={!native || !settings.sttEnabled} onClick={() => void bridge.listen().catch(report)}><Mic size={17}/></button>
        <button type="button" className="icon-button" aria-label="Detener" title="Detener respuesta y voz" onClick={() => void bridge.abort().catch(report)}><Square size={15}/></button>
        <small>Enter envía · Shift+Enter nueva línea</small><button className="send-button" aria-label="Enviar mensaje" disabled={sending || pending || !canSendMessage(text, connection.state)}><ArrowUp size={19}/></button>
      </div>
    </form>
    <div className="conversation-footer"><details className="quick-commands"><summary>Accesos rápidos</summary><div>{commands.map(item => <button key={item.text} onClick={() => fill(item.text)}>{item.label}<code>{item.text}</code></button>)}</div></details><span>Los comandos Core se consultan localmente.</span></div>
  </section>;
}
