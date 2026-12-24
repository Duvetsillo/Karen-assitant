import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
vi.mock('../src/native', () => ({ bridge: {} }));
import { Markdown } from '../src/chat/markdown';
const html = (text: string, query?: string) => renderToStaticMarkup(createElement(Markdown, { text, query }));
describe('formato de respuestas', () => {
  it('da formato a lo habitual', () => {
    expect(html('## Título\n\nHola **mundo** y *aire* con `x = 1`')).toBe('<h4>Título</h4><p>Hola <strong>mundo</strong> y <em>aire</em> con <code>x = 1</code></p>');
    expect(html('1. uno\n2. dos\n   - dentro\n3. tres')).toBe('<ol start="1"><li>uno</li><li>dos<ul><li>dentro</li></ul></li><li>tres</li></ol>');
    expect(html('| a | b |\n|---|:-:|\n| 1 | 2 |')).toContain('<td>1</td><td>2</td>');
    expect(html('> cita\n\n---')).toBe('<blockquote><p>cita</p></blockquote><hr/>');
  });
  it('conserva texto que solo parece formato', () => {
    expect(html('2 * 3 * 4 y nombre_de_archivo_x')).toBe('<p>2 * 3 * 4 y nombre_de_archivo_x</p>');
    expect(html('línea 1\nlínea 2')).toBe('<p>línea 1\nlínea 2</p>');
    expect(html('```py\na * b\n**no**')).toContain('a * b\n**no**');
  });
  it('no interpreta HTML, imágenes ni otros protocolos', () => {
    expect(html('<img src=x onerror=alert(1)>')).toBe('<p>&lt;img src=x onerror=alert(1)&gt;</p>');
    expect(html('[x](javascript:alert(1))')).not.toContain('<a');
    expect(html('![x](https://a.b/c.png)')).not.toContain('<img');
    expect(html('mira https://a.b/c.')).toContain('<a href="https://a.b/c"');
  });
  it('marca la búsqueda sin distinguir acentos', () => { expect(html('Una canción', 'cancion')).toBe('<p>Una <mark>canción</mark></p>'); });
  it('termina con entradas repetitivas', () => { const start = Date.now(); html('**a '.repeat(4000)); html('*a_'.repeat(4000)); html('[a](https://'.repeat(3000)); expect(Date.now() - start).toBeLessThan(3000); });
});
