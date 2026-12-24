import type { PetStyle } from '../../shared/types';

type Ctx = CanvasRenderingContext2D;
export type Creature = 'fox' | 'axolotl' | 'dragon';
export const isCreature = (style: PetStyle): style is Creature => style === 'fox' || style === 'axolotl' || style === 'dragon';
/** Las branquias y aletas laterales necesitan más ancho; el pivote conserva la proporción .51/.9 de las orejas. */
export const finSize = (style: PetStyle): [number, number] => style === 'axolotl' || style === 'dragon' ? [430, 300] : [150, 260];
export const creatureBody: Record<Creature, string[]> = {
  fox: ['#ffeccf', '#ffb685', '#ee7a5e', '#dc86ae'],
  axolotl: ['#fff4fb', '#ffd0e7', '#ee9ac9', '#c6a2ee'],
  dragon: ['#ecfff8', '#a9f0de', '#4fb3ad', '#8fb2ea'],
};
function gradient(c: Ctx, box: [number, number, number, number], colors: string[]) {
  const g = c.createLinearGradient(...box);
  colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
  return g;
}
/** Mismo vidrio que el cuerpo: resplandor, relleno, sombra fina y borde claro. */
function glass(c: Ctx, path: () => void, fill: CanvasGradient, glow: string, blur: number, inside?: () => void) {
  path(); c.shadowColor = glow; c.shadowBlur = blur; c.fillStyle = fill; c.fill(); c.shadowBlur = 0;
  if (inside) { c.save(); path(); c.clip(); inside(); c.restore(); }
  path(); c.lineJoin = 'round'; c.strokeStyle = '#4b558f70'; c.lineWidth = 4; c.stroke();
  c.strokeStyle = '#f0fbffbf'; c.lineWidth = 1.6; c.stroke();
}
/** Desvanece la raíz: el cuerpo es translúcido y dejaría ver el corte de la pieza. */
function fadeRoot(c: Ctx, mask: CanvasGradient) {
  mask.addColorStop(0, '#000'); mask.addColorStop(1, '#0000');
  c.save(); c.globalCompositeOperation = 'destination-out'; c.fillStyle = mask; c.fillRect(0, 0, 430, 300); c.restore();
}
function line(c: Ctx, points: number[], color: string, width: number) {
  c.beginPath(); c.moveTo(points[0], points[1]);
  if (points.length > 4) c.quadraticCurveTo(points[2], points[3], points[4], points[5]); else c.lineTo(points[2], points[3]);
  c.strokeStyle = color; c.lineWidth = width; c.lineCap = 'round'; c.stroke();
}
/** Cuernos, detrás de la cabeza. */
export function paintBehindHead(c: Ctx, style: Creature, blur: number) {
  if (style !== 'dragon') return;
  for (const side of [-1, 1]) {
    c.save(); c.translate(256, 0); c.scale(side, 1);
    glass(c, () => { c.beginPath(); c.moveTo(38, 142); c.bezierCurveTo(44, 104, 58, 78, 84, 52); c.bezierCurveTo(90, 48, 95, 52, 94, 60); c.bezierCurveTo(94, 92, 90, 120, 78, 150); c.closePath(); },
      gradient(c, [80, 50, 55, 150], ['#fffdf0', '#ffe9c4', '#e3b08e']), '#ffe2b8', blur, () => {
        for (const [y, dx] of [[76, 0], [94, -5], [112, -11]]) line(c, [50 + dx, y - 4, 74 + dx, y + 8, 100, y + 4], '#c98f7088', 3);
      });
    c.restore();
  }
}
/** Dibujo interior del cuerpo, ya recortado a su silueta. */
export function paintMarks(c: Ctx, style: Creature, accent: string) {
  if (style === 'fox') {
    c.beginPath(); c.moveTo(95, 318); c.bezierCurveTo(150, 306, 190, 336, 256, 326); c.bezierCurveTo(322, 336, 362, 306, 417, 318);
    c.lineTo(417, 410); c.lineTo(95, 410); c.closePath();
    c.fillStyle = gradient(c, [0, 312, 0, 400], ['#fffaf0e6', '#ffeedfe0', '#f1cfd6d9']); c.fill();
    for (const [x, y, w, h, r] of [[256, 158, 7, 20, 0], [234, 164, 5, 14, -.35], [278, 164, 5, 14, .35]]) {
      c.save(); c.translate(x, y); c.rotate(r); c.beginPath(); c.moveTo(0, -h); c.quadraticCurveTo(w * 1.6, 0, 0, h); c.quadraticCurveTo(-w * 1.6, 0, 0, -h);
      c.fillStyle = r ? '#f4ffffd9' : accent; c.shadowColor = accent; c.shadowBlur = 8; c.fill(); c.restore();
    }
  } else if (style === 'axolotl') {
    for (const [x, y, r] of [[256, 148, 10], [226, 156, 7.5], [286, 156, 7.5], [201, 168, 5], [311, 168, 5], [132, 316, 5], [380, 316, 5], [146, 334, 3.5], [366, 334, 3.5]]) {
      c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = '#e56fb273'; c.fill();
    }
  } else {
    c.beginPath(); c.moveTo(192, 410); c.bezierCurveTo(184, 350, 210, 326, 256, 326); c.bezierCurveTo(302, 326, 328, 350, 320, 410); c.closePath();
    c.fillStyle = gradient(c, [0, 326, 0, 400], ['#fffbeae6', '#fff0d2d9', '#f0d0b8cc']); c.fill();
    for (const y of [366, 382]) line(c, [196, y, 256, y + 12, 316, y], '#c99a7a66', 2.5);
    for (const [x, y, r] of [[318, 150, 8], [340, 164, 6], [300, 142, 5], [354, 182, 4], [128, 312, 5], [140, 330, 4], [384, 312, 5], [372, 330, 4]]) {
      c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = '#2f94a066'; c.fill();
    }
  }
}
export function paintFin(c: Ctx, style: Creature, blur: number) {
  if (style === 'fox') {
    const ear = () => { c.beginPath(); c.moveTo(74, 246); c.bezierCurveTo(30, 214, 6, 172, 12, 122); c.bezierCurveTo(16, 84, 28, 54, 38, 22); c.bezierCurveTo(41, 12, 51, 12, 57, 20); c.bezierCurveTo(104, 68, 140, 122, 134, 178); c.bezierCurveTo(130, 208, 108, 230, 74, 246); c.closePath(); };
    glass(c, ear, gradient(c, [30, 20, 100, 240], ['#fff1de', '#ffb488', '#ec866c', '#f7b79c']), '#ffb79a', blur, () => {
      c.beginPath(); c.moveTo(74, 246); c.bezierCurveTo(44, 206, 28, 168, 33, 126); c.bezierCurveTo(36, 96, 44, 76, 50, 56); c.bezierCurveTo(84, 92, 114, 134, 108, 178); c.bezierCurveTo(104, 206, 94, 226, 74, 246); c.closePath();
      c.fillStyle = gradient(c, [50, 60, 80, 230], ['#a5588c', '#6d3f7f', '#8c5590']); c.fill();
      c.beginPath(); c.moveTo(28, 226); c.quadraticCurveTo(34, 190, 40, 158); c.quadraticCurveTo(52, 172, 56, 186); c.quadraticCurveTo(62, 160, 72, 140); c.quadraticCurveTo(82, 164, 84, 190); c.quadraticCurveTo(94, 178, 104, 170); c.quadraticCurveTo(106, 200, 112, 230); c.closePath();
      c.fillStyle = '#fff4e8d9'; c.fill();
      line(c, [24, 118, 27, 74, 44, 32], '#ffffff80', 4);
    });
    return;
  }
  // Pivote (219, 270): las piezas nacen dentro de la cabeza y se abren hacia la izquierda.
  if (style === 'axolotl') {
    for (const [degrees, length] of [[-6, 176], [-47, 192], [-88, 196]]) {
      c.save(); c.translate(219, 262); c.rotate(degrees * Math.PI / 180);
      const strokes = (extra: number, color: string | CanvasGradient) => {
        c.strokeStyle = color; c.lineCap = 'round';
        for (let i = 0; i < 8; i++) for (const side of [-1, 1]) {
          const y = -(52 + i * (length - 66) / 7.6), reach = 23 - i * 1.6;
          c.beginPath(); c.moveTo(0, y); c.quadraticCurveTo(side * reach * .7, y - 3, side * reach, y - 13); c.lineWidth = 7.5 + extra; c.stroke();
        }
        c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(4, -length * .5, 0, -length); c.lineWidth = 15 + extra; c.stroke();
      };
      c.shadowColor = '#ff8fd0'; c.shadowBlur = blur; strokes(3.2, '#ffe3f3'); c.shadowBlur = 0;
      strokes(0, gradient(c, [0, -length, 0, 0], ['#ffc4e6', '#f57cc0', '#d85aa8', '#e58fd0']));
      line(c, [0, -40, 4, -length * .5, 0, -length + 4], '#fff0f9b0', 3);
      c.restore();
    }
    fadeRoot(c, c.createRadialGradient(219, 270, 24, 219, 270, 62));
    return;
  }
  c.save(); c.translate(219, 262); c.rotate(-.88);
  glass(c, () => { c.beginPath(); c.moveTo(-26, 0); c.bezierCurveTo(-46, -64, -44, -120, -8, -192); c.bezierCurveTo(-4, -200, 4, -198, 7, -190); c.bezierCurveTo(40, -132, 46, -66, 26, 0); c.closePath(); },
    gradient(c, [0, -195, 0, 0], ['#f0fff8', '#9beeda', '#55b9b2', '#8fd8d8']), '#8ff0dc', blur, () => {
      c.beginPath(); c.moveTo(-10, -20); c.bezierCurveTo(-26, -70, -24, -116, -2, -164); c.bezierCurveTo(24, -118, 26, -70, 12, -20); c.closePath();
      c.fillStyle = gradient(c, [0, -164, 0, -20], ['#ffe3b8d9', '#ffb58ad0', '#f09a8a80']); c.fill();
      line(c, [0, -30, 4, -90, -1, -150], '#fff6e6a0', 3);
    });
  c.restore();
  fadeRoot(c, c.createRadialGradient(219, 270, 24, 219, 270, 62));
}
/** Lienzo 260×260, base en (40, 200). */
export function paintTail(c: Ctx, style: PetStyle, accent: string, blur: number) {
  if (style !== 'fox' && style !== 'dragon') return;
  if (style === 'fox') {
    const tail = () => { c.beginPath(); c.moveTo(24, 186); c.bezierCurveTo(80, 176, 128, 160, 154, 128); c.bezierCurveTo(176, 100, 182, 64, 176, 22); c.bezierCurveTo(176, 14, 183, 12, 189, 18); c.bezierCurveTo(226, 56, 244, 102, 236, 150); c.bezierCurveTo(222, 236, 110, 250, 30, 224); c.closePath(); };
    glass(c, tail, gradient(c, [190, 20, 70, 230], ['#ffe6cc', '#ffb68c', '#e9836c', '#f0a08c']), '#ffb79a', blur, () => {
      c.beginPath(); c.moveTo(160, 0); c.lineTo(260, 0); c.lineTo(260, 120); c.quadraticCurveTo(236, 98, 230, 84); c.quadraticCurveTo(224, 108, 212, 124); c.quadraticCurveTo(206, 98, 198, 84); c.quadraticCurveTo(190, 102, 172, 112); c.lineTo(150, 100); c.closePath();
      c.fillStyle = gradient(c, [0, 14, 0, 124], ['#f6ffff', accent, '#8fc8f0']); c.fill();
      line(c, [60, 214, 160, 226, 212, 146], '#ffffff59', 7);
    });
  } else {
    glass(c, () => { c.beginPath(); c.moveTo(24, 176); c.bezierCurveTo(74, 208, 150, 208, 172, 150); c.bezierCurveTo(178, 134, 180, 118, 184, 104); c.lineTo(204, 108); c.bezierCurveTo(206, 132, 202, 154, 192, 174); c.bezierCurveTo(164, 236, 76, 246, 24, 216); c.closePath(); },
      gradient(c, [190, 100, 60, 230], ['#c9fff0', '#7fdccb', '#4fb3ad', '#79c4d8']), '#8ff0dc', blur, () => line(c, [60, 218, 152, 224, 186, 150], '#ffffff59', 5));
    glass(c, () => { c.beginPath(); c.moveTo(200, 42); c.lineTo(222, 76); c.lineTo(194, 116); c.lineTo(174, 74); c.closePath(); },
      gradient(c, [180, 45, 215, 112], ['#ffffff', '#ffc4ee', '#c77bea']), '#ff9fe6', blur, () => { line(c, [200, 42, 194, 116], '#ffffffa0', 2); line(c, [174, 74, 222, 76], '#ffffff80', 2); });
  }
  fadeRoot(c, c.createLinearGradient(30, 0, 78, 0));
}
/** Lienzo 200×200, ala derecha con base en (20, 120). */
export function paintWing(c: Ctx, style: PetStyle, blur: number) {
  if (style !== 'dragon') return;
  glass(c, () => { c.beginPath(); c.moveTo(16, 104); c.bezierCurveTo(50, 78, 84, 46, 158, 20); c.quadraticCurveTo(166, 18, 167, 26); c.quadraticCurveTo(154, 52, 170, 84); c.quadraticCurveTo(140, 88, 146, 128); c.quadraticCurveTo(112, 118, 104, 158); c.quadraticCurveTo(70, 134, 20, 146); c.closePath(); },
    gradient(c, [150, 20, 50, 150], ['#fff0d2', '#ffc796', '#f09a82', '#e08fb0']), '#ffc296', blur, () => {
      for (const p of [[20, 116, 90, 66, 160, 26], [22, 122, 96, 88, 166, 82], [24, 128, 90, 112, 142, 124]]) line(c, p, '#c9686c70', 4);
      line(c, [40, 96, 90, 56, 146, 32], '#ffffff80', 4);
    });
  fadeRoot(c, c.createLinearGradient(22, 0, 62, 0));
}
