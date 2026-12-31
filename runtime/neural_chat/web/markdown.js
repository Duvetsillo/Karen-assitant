// Small Markdown subset built with DOM nodes: model text never becomes HTML.
export function parse(source) {
  const blocks = [], lines = source.replace(/\r/g, '').split('\n');
  const item = /^\s*(?:([-*+])|(\d+)[.)])\s+(.*)$/, row = line => line.trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim());
  for (let i = 0; i < lines.length;) {
    const line = lines[i]; let match;
    if (!line.trim()) { i++; continue; }
    if ((match = line.match(/^\s*```\s*([\w+-]*)/))) {
      const body = []; i++;
      while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) body.push(lines[i++]);
      i++; blocks.push({type: 'code', language: match[1], text: body.join('\n')});
    } else if ((match = line.match(/^(#{1,6})\s+(.*)$/))) { blocks.push({type: 'heading', text: match[2]}); i++; }
    else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { blocks.push({type: 'rule'}); i++; }
    else if (line.includes('|') && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(lines[i + 1] || '') && lines[i + 1].includes('|')) {
      const head = row(line), rows = []; i += 2;
      while (i < lines.length && lines[i].includes('|')) rows.push(row(lines[i++]));
      blocks.push({type: 'table', head, rows});
    } else if ((match = line.match(item))) {
      const ordered = Boolean(match[2]), start = Number(match[2] || 1), items = [];
      while (i < lines.length && (match = lines[i].match(item)) && Boolean(match[2]) === ordered) {
        let text = match[3]; i++;
        while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !item.test(lines[i])) text += ' ' + lines[i++].trim();
        items.push(text);
        if (!lines[i]?.trim() && item.test(lines[i + 1] || '')) i++;
      }
      blocks.push({type: 'list', ordered, start, items});
    } else if (/^\s*>/.test(line)) {
      const body = []; while (i < lines.length && /^\s*>/.test(lines[i])) body.push(lines[i++].replace(/^\s*>\s?/, ''));
      blocks.push({type: 'quote', text: body.join('\n')});
    } else {
      const body = [];
      do body.push(lines[i++]); while (i < lines.length && lines[i].trim() && !/^\s*(```|#{1,6}\s|>)/.test(lines[i]) && !item.test(lines[i]));
      blocks.push({type: 'text', text: body.join('\n')});
    }
  }
  return blocks;
}

export function inline(text) {
  const parts = [], pattern = /`([^`\n]+)`|\*\*(.+?)\*\*|\*([^\s*](?:[^*\n]*[^\s*])?)\*|\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g;
  let last = 0;
  for (const m of text.matchAll(pattern)) {
    if (m.index > last) parts.push({text: text.slice(last, m.index)});
    parts.push(m[1] != null ? {tag: 'code', text: m[1]} : m[2] != null ? {tag: 'strong', text: m[2]}
      : m[3] != null ? {tag: 'em', text: m[3]} : {tag: 'a', text: m[4], href: m[5]});
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push({text: text.slice(last)});
  return parts;
}

export function render(source) {
  const root = document.createDocumentFragment();
  const make = (tag, text) => {
    const element = document.createElement(tag);
    for (const part of inline(text ?? '')) {
      if (!part.tag) { element.append(part.text); continue; }
      const child = document.createElement(part.tag); child.textContent = part.text;
      if (part.href) Object.assign(child, {href: part.href, target: '_blank', rel: 'noopener noreferrer'});
      element.append(child);
    }
    return element;
  };
  for (const block of parse(source)) {
    if (block.type === 'code') {
      const pre = document.createElement('pre'), code = document.createElement('code');
      code.textContent = block.text; pre.append(code); pre.tabIndex = 0; root.append(pre);
    } else if (block.type === 'list') {
      const list = document.createElement(block.ordered ? 'ol' : 'ul');
      if (block.ordered) list.start = block.start;
      list.append(...block.items.map(text => make('li', text))); root.append(list);
    } else if (block.type === 'table') {
      const box = document.createElement('div'), table = document.createElement('table'); box.className = 'table'; box.tabIndex = 0;
      [block.head, ...block.rows].forEach((cells, i) => { const tr = document.createElement('tr'); tr.append(...cells.map(cell => make(i ? 'td' : 'th', cell))); table.append(tr); });
      box.append(table); root.append(box);
    } else if (block.type === 'rule') root.append(document.createElement('hr'));
    else root.append(make({heading: 'h3', quote: 'blockquote', text: 'p'}[block.type], block.text));
  }
  return root;
}
