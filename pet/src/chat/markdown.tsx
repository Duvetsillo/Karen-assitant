import { Fragment, useState, type ReactNode } from 'react';
import { Check, Copy } from 'lucide-react';
import { fold } from '../../shared/fold';
import { bridge } from '../native';
import { report } from '../state/store';

export const copyText = (text: string) => bridge.copyText ? bridge.copyText(text) : navigator.clipboard.writeText(text);

/** Marca coincidencias sin distinguir mayúsculas ni acentos. */
export function highlight(text: string, query = ''): ReactNode {
  const needle = fold(query.normalize('NFC').trim());
  if (!needle) return text;
  const source = text.normalize('NFC'), haystack = fold(source), parts: ReactNode[] = [];
  let from = 0;
  for (let at = haystack.indexOf(needle); at >= 0; at = haystack.indexOf(needle, from)) {
    parts.push(source.slice(from, at), <mark key={at}>{source.slice(at, at + needle.length)}</mark>);
    from = at + needle.length;
  }
  return parts.length ? [...parts, source.slice(from)] : text;
}

const INLINE = /(`+)(.+?)\1(?!`)|\*\*(\S|\S[^\n]*?\S)\*\*|(?<![*\w])\*(?![\s*])([^*\n]*[^*\s])\*(?![*\w])|(?<!\w)_(?![\s_])([^_\n]*[^_\s])_(?!\w)|~~(?!\s)([^~\n]+)~~|\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>()]*[^\s<>().,;:!?'"»*_])/g;
function inline(text: string, query?: string): ReactNode {
  const out: ReactNode[] = [];
  let from = 0;
  for (const match of text.matchAll(INLINE)) {
    const key = match.index;
    if (key > from) out.push(<Fragment key={`t${from}`}>{highlight(text.slice(from, key), query)}</Fragment>);
    from = key + match[0].length;
    if (match[2] !== undefined) out.push(<code key={key}>{highlight(match[2], query)}</code>);
    else if (match[3] !== undefined) out.push(<strong key={key}>{inline(match[3], query)}</strong>);
    else if (match[4] !== undefined || match[5] !== undefined) out.push(<em key={key}>{inline(match[4] ?? match[5], query)}</em>);
    else if (match[6] !== undefined) out.push(<del key={key}>{inline(match[6], query)}</del>);
    else {
      const url = match[8] ?? match[9];
      out.push(<a key={key} href={url} title={url} onClick={event => { event.preventDefault(); void bridge.openLink?.(url).catch(report); }}>{highlight(match[7] ?? url, query)}</a>);
    }
  }
  if (from < text.length) out.push(<Fragment key={`t${from}`}>{highlight(text.slice(from), query)}</Fragment>);
  return out;
}

function CodeBlock({ code, language, query }: { code: string; language: string; query?: string }) {
  const [copied, setCopied] = useState(false);
  return <div className="code-block"><div><span>{language || 'texto'}</span>
    <button aria-label="Copiar código" onBlur={() => setCopied(false)} onClick={() => void copyText(code).then(() => setCopied(true)).catch(report)}>{copied ? <Check size={13}/> : <Copy size={13}/>}{copied ? 'Copiado' : 'Copiar'}</button></div>
    <pre tabIndex={0} aria-label="Código"><code>{highlight(code, query)}</code></pre></div>;
}

const FENCE = /^\s*(```+|~~~+)\s*([\w+#.-]*)[^`]*$/, ITEM = /^(\s*)(?:([-*+•])|(\d{1,4})[.)])\s+(.*)$/, HEADING = /^\s{0,3}(#{1,6})\s+(.+?)\s*#*$/;
const RULE = /^\s{0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/, SEPARATOR = /^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$/;
const cells = (row: string) => row.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, '|'));

/** Convierte la notación habitual del modelo en elementos de React. Nunca interpreta HTML ni carga imágenes. */
export function Markdown({ text, query }: { text: string; query?: string }) { return blocks(text.split('\n'), query, 0); }

function blocks(lines: string[], query: string | undefined, depth: number): ReactNode[] {
  const out: ReactNode[] = [];
  const isTable = (i: number) => lines[i].includes('|') && i + 1 < lines.length && lines[i + 1].includes('-') && lines[i + 1].includes('|') && SEPARATOR.test(lines[i + 1]);
  const starts = (i: number) => FENCE.test(lines[i]) || HEADING.test(lines[i]) || RULE.test(lines[i]) || ITEM.test(lines[i]) || /^\s*>/.test(lines[i]) || isTable(i);
  for (let i = 0; i < lines.length;) {
    const key = i, line = lines[i];
    if (!line.trim()) { i++; continue; }
    const fence = FENCE.exec(line);
    if (fence) {
      const code: string[] = [], close = new RegExp(`^\\s*${fence[1][0]}{${fence[1].length},}\\s*$`);
      for (i++; i < lines.length && !close.test(lines[i]); i++) code.push(lines[i]);
      i++; out.push(<CodeBlock key={key} code={code.join('\n')} language={fence[2]} query={query}/>); continue;
    }
    const heading = HEADING.exec(line);
    if (heading) { const Tag = (['h3', 'h4', 'h5'] as const)[Math.min(heading[1].length, 3) - 1]; out.push(<Tag key={key}>{inline(heading[2], query)}</Tag>); i++; continue; }
    if (RULE.test(line)) { out.push(<hr key={key}/>); i++; continue; }
    if (isTable(i)) {
      const head = cells(line), rows: string[][] = [];
      for (i += 2; i < lines.length && lines[i].includes('|') && lines[i].trim(); i++) rows.push(cells(lines[i]));
      out.push(<div className="table-scroll" key={key} tabIndex={0}><table><thead><tr>{head.map((cell, c) => <th key={c}>{inline(cell, query)}</th>)}</tr></thead>
        <tbody>{rows.map((row, r) => <tr key={r}>{head.map((_, c) => <td key={c}>{inline(row[c] ?? '', query)}</td>)}</tr>)}</tbody></table></div>); continue;
    }
    if (/^\s*>/.test(line) && depth < 6) {
      const quote: string[] = [];
      for (; i < lines.length && /^\s*>/.test(lines[i]); i++) quote.push(lines[i].replace(/^\s*>\s?/, ''));
      out.push(<blockquote key={key}>{blocks(quote, query, depth + 1)}</blockquote>); continue;
    }
    const first = ITEM.exec(line);
    if (first && depth < 6) {
      const base = first[1].length, ordered = first[3] !== undefined, items: string[][] = [];
      for (; i < lines.length; i++) {
        const item = ITEM.exec(lines[i]);
        if (item && item[1].length <= base + 1) { if ((item[3] !== undefined) !== ordered || item[1].length < base) break; items.push([item[4]]); }
        else if (!lines[i].trim()) { const next = lines[i + 1]; if (!next?.trim() || (!/^\s{2,}/.test(next) && !ITEM.test(next))) break; items.at(-1)!.push(''); }
        else if (/^\s/.test(lines[i]) && lines[i].search(/\S/) > base) items.at(-1)!.push(lines[i].slice(Math.min(lines[i].search(/\S/), base + (ordered ? 3 : 2))));
        else break;
      }
      const children = items.map((item, n) => <li key={n}>{item.length === 1 ? inline(item[0], query) : <>{inline(item[0], query)}{blocks(item.slice(1), query, depth + 1)}</>}</li>);
      out.push(ordered ? <ol key={key} start={Number(first[3])}>{children}</ol> : <ul key={key}>{children}</ul>); continue;
    }
    const paragraph = [line];
    for (i++; i < lines.length && lines[i].trim() && !starts(i); i++) paragraph.push(lines[i]);
    out.push(<p key={key}>{inline(paragraph.join('\n'), query)}</p>);
  }
  return out;
}
