import { useEffect, useState } from 'react';
import { AlarmClock, Check, Clock3, Timer, X } from 'lucide-react';
import { describeTime, reminderCommand, type Reminder } from '../../shared/reminders';
import { bridge } from '../native';
import { report, useStore } from '../state/store';
import './reminders.css';

const act = (action: 'remove' | 'snooze', id: string, minutes?: number) => void bridge.reminders?.(action, id, minutes).catch(report);

export function DueReminder({ item }: { item: Reminder }) {
  const late = item.firedAt! - item.at > 60000;
  return <section className="initiative-notice due-reminder" role="alert" aria-label="Recordatorio de Karen">
    <div className="initiative-notice-heading"><span><AlarmClock size={14}/> {item.kind === 'timer' ? 'Temporizador' : 'Recordatorio'}{late ? ` · era para ${describeTime(item.at)}` : ''}</span></div>
    <p>{item.text}</p>
    <div className="initiative-notice-actions">
      <button onClick={() => act('remove', item.id)}><Check size={14}/>Listo</button>
      <button onClick={() => act('snooze', item.id, 10)}><Clock3 size={14}/>En 10 min</button>
    </div>
  </section>;
}

export function RemindersPanel() {
  const items = useStore(s => s.reminders), native = useStore(s => s.native);
  const [phrase, setPhrase] = useState(''), [busy, setBusy] = useState(false), [now, setNow] = useState(Date.now());
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 15000); return () => clearInterval(timer); }, []);
  const disabled = !native || !bridge.reminders || !items;
  const command = phrase.trim() ? reminderCommand(phrase) ?? reminderCommand('recuérdame ' + phrase) : undefined;
  const add = async (value: string) => {
    setBusy(true);
    try { await bridge.reminders!('create', value); setPhrase(current => current === value ? '' : current); }
    catch (error) { report(error); }
    finally { setBusy(false); }
  };
  const due = items?.filter(item => item.firedAt) ?? [], waiting = items?.filter(item => !item.firedAt) ?? [];
  return <div className="reminders-page">
    <form className="reminder-form" onSubmit={event => { event.preventDefault(); if (command?.action === 'create' && !busy) void add(phrase); }}>
      <label htmlFor="reminder-phrase">¿Qué te recuerdo y cuándo?</label>
      <div><input id="reminder-phrase" value={phrase} maxLength={500} disabled={disabled} autoComplete="off" placeholder="mañana a las 9 a. m. llamar al banco" onChange={event => setPhrase(event.target.value)}/>
        <button className="primary" disabled={disabled || busy || command?.action !== 'create'}>Añadir</button></div>
      <p className="reminder-preview" aria-live="polite">{command?.action === 'create' ? `${command.text} · ${describeTime(command.at)}` : command?.action === 'explain' ? command.message : 'También puedes decírselo en la conversación o en la barra rápida.'}</p>
      <div className="reminder-timers" aria-label="Temporizadores rápidos">{[5, 15, 30, 60].map(minutes => <button type="button" key={minutes} disabled={disabled || busy} onClick={() => void add(`temporizador de ${minutes} minutos`)}><Timer size={14}/>{minutes === 60 ? '1 hora' : `${minutes} min`}</button>)}</div>
    </form>
    {due.length > 0 && <section aria-label="Avisos por atender">{due.map(item => <DueReminder key={item.id} item={item}/>)}</section>}
    <section className="reminder-list"><h2>Pendientes</h2>
      {waiting.length ? <ul>{waiting.map(item => <li key={item.id}>{item.kind === 'timer' ? <Timer size={17}/> : <AlarmClock size={17}/>}<div><strong>{item.text}</strong><time dateTime={new Date(item.at).toISOString()}>{describeTime(item.at, now)}</time></div>
        <button className="icon-button" aria-label={`Quitar ${item.text}`} title="Quitar" onClick={() => act('remove', item.id)}><X size={15}/></button></li>)}</ul> : <p>No hay nada pendiente.</p>}
    </section>
    <p className="quiet-note">{disabled ? 'Los recordatorios necesitan Karen para Windows.' : 'Suenan mientras Karen está abierta. Si estaba cerrada, verás los vencidos al volver a abrirla.'}</p>
  </div>;
}
