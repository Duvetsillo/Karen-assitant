import { memo, useState } from 'react';
import { Check, Copy, CornerDownRight } from 'lucide-react';
import type { ChatMessage } from '../../shared/types';
import { report } from '../state/store';
import { copyText, highlight, Markdown } from './markdown';

/** Tu mensaje se muestra tal como lo escribiste; solo la respuesta recibe formato. */
export const MessageBubble = memo(function MessageBubble({ message, query, onLocate }: { message: ChatMessage; query?: string; onLocate?: (id: string) => void }) {
  const [copied, setCopied] = useState(false);
  return <article className={`message ${message.role}`} data-message={message.id} tabIndex={-1} aria-busy={Boolean(message.pending)}>
    <div className="message-meta">
      <span>{message.role === 'user' ? 'Tú' : 'Karen'}</span>
      {onLocate && <button className="message-locate" onClick={() => onLocate(message.id)}><CornerDownRight size={13}/>Ver en la conversación</button>}
      {message.pending ? <span className="message-working"><i/><i/><i/><span>Respondiendo</span></span> :
        <button className="message-copy" aria-label="Copiar mensaje" title={copied ? 'Copiado' : 'Copiar mensaje'}
          onBlur={() => setCopied(false)} onClick={() => void copyText(message.text).then(() => setCopied(true)).catch(report)}>
          {copied ? <Check size={14}/> : <Copy size={14}/>}<span>{copied ? 'Copiado' : 'Copiar'}</span>
        </button>}
    </div>
    {message.text ? message.role === 'user' ? <p>{highlight(message.text, query)}</p> : <Markdown text={message.text} query={query}/> : message.pending ? <p className="message-placeholder">Preparando respuesta…</p> : null}
  </article>;
});
