import { Texture } from "pixi.js";
import type { PetStyle } from '../../shared/types';
import { creatureBody, finSize, isCreature, paintBehindHead, paintFin, paintMarks, paintTail, paintWing } from './creatures';
import { DESKTOP_RESOLUTION, type AvatarResolution } from '../../shared/avatar-resolution';
type Painter = (ctx: CanvasRenderingContext2D) => void;
function paint(w: number, h: number, draw: Painter, resolution = 1): Texture {
  const canvas = document.createElement("canvas");
  canvas.width = w * resolution;
  canvas.height = h * resolution;
  const ctx = canvas.getContext("2d")!;
  ctx.scale(resolution, resolution);
  draw(ctx);
  return Texture.from({ resource: canvas, resolution, autoGenerateMipmaps: resolution > 1 });
}
function bodyPath(c: CanvasRenderingContext2D, style: PetStyle) {
  c.beginPath();
  if (style === 'aurora') {
    c.moveTo(256, 108);
    c.bezierCurveTo(314, 147, 403, 184, 399, 279);
    c.bezierCurveTo(395, 355, 343, 396, 256, 397);
    c.bezierCurveTo(169, 396, 117, 355, 113, 279);
    c.bezierCurveTo(109, 184, 198, 147, 256, 108);
    c.closePath();
    return;
  }
  if (style === 'ember') {
    c.moveTo(256, 119);
    c.bezierCurveTo(331, 121, 389, 177, 391, 249);
    c.bezierCurveTo(393, 304, 362, 343, 311, 369);
    c.quadraticCurveTo(289, 382, 256, 407);
    c.quadraticCurveTo(223, 382, 201, 369);
    c.bezierCurveTo(150, 343, 119, 304, 121, 249);
    c.bezierCurveTo(123, 177, 181, 121, 256, 119);
    c.closePath();
    return;
  }
  if (style === 'sprite') {
    c.moveTo(256, 113);
    c.bezierCurveTo(341, 113, 390, 172, 385, 249);
    c.bezierCurveTo(394, 330, 346, 394, 256, 399);
    c.bezierCurveTo(166, 394, 118, 330, 127, 249);
    c.bezierCurveTo(122, 172, 171, 113, 256, 113);
    c.closePath();
    return;
  }
  if (style === 'bloom') {
    const cx = 256, cy = 260, inner = 139, outer = 180;
    c.moveTo(cx, cy - inner);
    for (let i = 0; i < 8; i++) {
      const mid = (i + 0.5) * Math.PI / 4 - Math.PI / 2;
      const end = (i + 1) * Math.PI / 4 - Math.PI / 2;
      c.quadraticCurveTo(cx + Math.cos(mid) * outer, cy + Math.sin(mid) * outer,
        cx + Math.cos(end) * inner, cy + Math.sin(end) * inner);
    }
    c.closePath();
    return;
  }
  if (style === 'orbit') {
    c.roundRect(112, 133, 288, 245, [105, 105, 80, 80]);
    return;
  }
  if (style === 'cloud') {
    c.moveTo(256, 139);
    c.bezierCurveTo(312, 95, 371, 134, 372, 181);
    c.bezierCurveTo(430, 189, 437, 263, 399, 292);
    c.bezierCurveTo(421, 346, 369, 398, 321, 374);
    c.bezierCurveTo(285, 417, 227, 410, 203, 377);
    c.bezierCurveTo(145, 403, 95, 359, 113, 311);
    c.bezierCurveTo(69, 277, 86, 204, 133, 193);
    c.bezierCurveTo(134, 140, 207, 111, 256, 139);
    c.closePath();
    return;
  }
  if (style === 'renewed' || style === 'nebula' || isCreature(style)) {
    c.moveTo(256, 122);
    c.bezierCurveTo(340, 118, 399, 158, 407, 238);
    c.bezierCurveTo(412, 290, 391, 320, 378, 345);
    c.bezierCurveTo(367, 367, 366, 390, 341, 391);
    c.bezierCurveTo(318, 392, 307, 372, 287, 378);
    c.bezierCurveTo(273, 383, 269, 399, 256, 399);
    c.bezierCurveTo(243, 399, 239, 383, 225, 378);
    c.bezierCurveTo(205, 372, 194, 392, 171, 391);
    c.bezierCurveTo(146, 390, 145, 367, 134, 345);
    c.bezierCurveTo(121, 320, 100, 290, 105, 238);
    c.bezierCurveTo(113, 158, 172, 118, 256, 122);
    c.closePath();
    return;
  }
  if (style === 'cape') {
    c.moveTo(256, 120);
    c.bezierCurveTo(338, 116, 395, 154, 402, 232);
    c.bezierCurveTo(407, 308, 350, 350, 256, 350);
    c.bezierCurveTo(162, 350, 105, 308, 110, 232);
    c.bezierCurveTo(117, 154, 174, 116, 256, 120);
    c.closePath();
    return;
  }
  c.moveTo(256, 126);
  c.bezierCurveTo(339, 117, 393, 155, 405, 233);
  c.bezierCurveTo(416, 285, 391, 319, 375, 340);
  c.bezierCurveTo(359, 361, 359, 386, 337, 389);
  c.bezierCurveTo(312, 394, 302, 366, 278, 380);
  c.bezierCurveTo(254, 400, 242, 405, 222, 388);
  c.bezierCurveTo(196, 368, 182, 398, 158, 380);
  c.bezierCurveTo(146, 369, 146, 351, 130, 331);
  c.bezierCurveTo(102, 296, 103, 244, 118, 202);
  c.bezierCurveTo(140, 146, 184, 120, 256, 126);
  c.closePath();
}
function garment(c: CanvasRenderingContext2D, accent: string, blur: number) {
  const path = () => {
    c.beginPath();
    c.moveTo(204, 322);
    c.bezierCurveTo(192, 368, 160, 398, 122, 422);
    c.bezierCurveTo(140, 442, 164, 440, 184, 424);
    c.bezierCurveTo(204, 443, 234, 444, 256, 430);
    c.bezierCurveTo(278, 444, 308, 443, 328, 424);
    c.bezierCurveTo(348, 440, 372, 442, 390, 422);
    c.bezierCurveTo(352, 398, 320, 368, 308, 322);
    c.closePath();
  };
  // Deja libre la barra de acciones que aparece bajo el personaje.
  c.save(); c.translate(0, 322); c.scale(1, .82); c.translate(0, -322);
  path();
  const cloth = c.createLinearGradient(150, 330, 350, 445);
  cloth.addColorStop(0, '#d5d0ff'); cloth.addColorStop(.45, '#9189e4'); cloth.addColorStop(1, '#5b52b4');
  c.shadowColor = accent; c.shadowBlur = blur; c.fillStyle = cloth; c.fill(); c.shadowBlur = 0;
  c.save(); path(); c.clip();
  const shade = c.createLinearGradient(0, 335, 0, 385);
  shade.addColorStop(0, '#2c2470aa'); shade.addColorStop(1, '#2c247000');
  c.fillStyle = shade; c.fillRect(110, 320, 290, 70);
  c.lineCap = 'round';
  for (const [x, end, color] of [[232, 184, '#4a3fa066'], [280, 328, '#4a3fa066'], [218, 160, '#ffffff4d'], [262, 262, '#ffffff33']] as const) {
    c.beginPath(); c.moveTo(x, 345); c.quadraticCurveTo((x * 2 + end) / 3, 385, end, 430);
    c.strokeStyle = color; c.lineWidth = 6; c.stroke();
  }
  c.beginPath(); c.moveTo(122, 413);
  c.bezierCurveTo(140, 431, 164, 429, 184, 413); c.bezierCurveTo(204, 432, 234, 433, 256, 419);
  c.bezierCurveTo(278, 433, 308, 432, 328, 413); c.bezierCurveTo(348, 429, 372, 431, 390, 413);
  c.strokeStyle = accent; c.lineWidth = 3; c.shadowColor = accent; c.shadowBlur = blur * .6; c.stroke();
  c.restore();
  path(); c.strokeStyle = '#4b459570'; c.lineWidth = 5; c.stroke();
  c.strokeStyle = '#dcecffbf'; c.lineWidth = 1.7; c.stroke();
  c.restore();
}
function starfield(c: CanvasRenderingContext2D) {
  for (const [x, y, r, color] of [[150, 350, 120, '#e25fc8'], [365, 330, 105, '#8d4dff'], [265, 405, 95, '#36bfe8'], [345, 150, 75, '#b05cf0']] as const) {
    const cloud = c.createRadialGradient(x, y, 0, x, y, r);
    cloud.addColorStop(0, color + 'b8'); cloud.addColorStop(.5, color + '55'); cloud.addColorStop(1, color + '00');
    c.fillStyle = cloud; c.fillRect(90, 110, 340, 300);
  }
  c.fillStyle = '#ffffffd0';
  for (const [x, y, r] of [[262, 146, 2], [312, 178, 1.6], [128, 232, 2], [386, 262, 1.8], [150, 322, 1.8], [216, 356, 1.8], [310, 350, 2], [196, 180, 1.5], [338, 372, 1.5], [372, 200, 1.5]]) {
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
  }
  for (const [x, y, r] of [[292, 158, 8], [350, 182, 6], [134, 284, 6], [368, 318, 7], [184, 342, 7]]) {
    c.beginPath(); c.moveTo(x, y - r); c.quadraticCurveTo(x, y, x + r, y); c.quadraticCurveTo(x, y, x, y + r);
    c.quadraticCurveTo(x, y, x - r, y); c.quadraticCurveTo(x, y, x, y - r); c.fill();
  }
}
export function createPetTextures(accent: string, style: PetStyle = 'crystal', resolution: AvatarResolution = DESKTOP_RESOLUTION) {
  const bodyPaint = (w: number, h: number, draw: Painter) => paint(w, h, draw, resolution.body);
  const facePaint = (w: number, h: number, draw: Painter) => paint(w, h, draw, resolution.face);
  const detailPaint = (w: number, h: number, draw: Painter) => paint(w, h, draw, resolution.details);
  const finish = style;
  if (style === 'midnight') style = 'orbit';
  const clean = style === 'renewed' || style === 'cape' || style === 'nebula' || isCreature(style);
  const body = bodyPaint(512, 512, (c) => {
    if (style === 'cape') garment(c, accent, 12 * resolution.body);
    if (isCreature(style)) paintBehindHead(c, style, 10 * resolution.body);
    bodyPath(c, style);
    c.shadowColor = accent;
    c.shadowBlur = (style === 'renewed' ? 9 : 14) * resolution.body;
    const outer = c.createLinearGradient(125, 140, 370, 385);
    const colors = style === 'cloud' ? ['#fff8ff', '#e9dff5', '#c1b8db', '#f0e2ef'] : style === 'orbit' ? ['#d9e7f5', '#9badc6', '#536780', '#abb7d4'] : style === 'sprite' ? ['#fff9e8', '#b8eaff', '#81c6e8', '#ae9de4'] : style === 'bloom' ? ['#fff2fa', '#ffd5ea', '#bcb6f3', '#f3d6f1'] : ['#e1f8ff', '#93d6ef', '#4e91bd', '#a494d2'];
    const variant = finish === 'aurora' ? ['#effff6', '#b5f5df', '#68b9b9', '#b6d4f8']
      : finish === 'ember' ? ['#fff7df', '#ffe2ad', '#d59b7b', '#f3c6b8']
      : finish === 'midnight' ? ['#b9caed', '#7e88b9', '#3c4c78', '#a79fcd']
      : finish === 'renewed' ? ['#ecfbff', '#b4e2f8', '#74aee0', '#a99fe2']
      : finish === 'cape' ? ['#efecff', '#c3bbfa', '#8078d2', '#a99be8']
      : finish === 'nebula' ? ['#8c86dc', '#4a42a6', '#261f68', '#5b3a9c']
      : isCreature(finish) ? creatureBody[finish] : colors;
    [0, 0.25, 0.6, 1].forEach((stop, i) => outer.addColorStop(stop, variant[i]));
    c.fillStyle = outer;
    c.fill();
    c.shadowBlur = 0;
    c.save();
    bodyPath(c, style);
    c.clip();
    const sheen = c.createRadialGradient(205, 173, 12, 256, 270, 180);
    sheen.addColorStop(0, "#e7fbffb3");
    sheen.addColorStop(0.45, "#b4ecff66");
    sheen.addColorStop(1, "#6d72d914");
    c.fillStyle = sheen;
    if (style === 'nebula') c.globalAlpha = .3; else if (isCreature(style)) c.globalAlpha = style === 'fox' ? .22 : .45;
    c.fillRect(90, 110, 340, 300);
    const belly = c.createRadialGradient(273, 338, 0, 270, 337, 100);
    belly.addColorStop(0, "#e5fdffbb");
    belly.addColorStop(0.5, "#c4deff44");
    belly.addColorStop(1, "#a59cff00");
    c.fillStyle = belly;
    if (style !== 'cape') c.fillRect(110, 270, 300, 145);
    c.globalAlpha = 1;
    if (style === 'nebula') starfield(c);
    if (isCreature(style)) paintMarks(c, style, accent);
    const edge = c.createLinearGradient(310, 160, 391, 340);
    edge.addColorStop(0, '#ffffff66'); edge.addColorStop(.5, '#c8efff22'); edge.addColorStop(1, '#efffff88');
    c.beginPath(); c.moveTo(344, 165); c.bezierCurveTo(392, 196, 396, 272, 366, 318);
    c.strokeStyle = edge; c.lineWidth = 12; c.lineCap = 'round'; c.stroke();
    for (let y = 130; style === 'crystal' && y < 405; y += 12) {
      c.fillStyle = y % 12 === 0 ? "#ffffff09" : "#162a5906";
      c.fillRect(100, y, 320, 1);
    }
    c.restore();
    bodyPath(c, style);
    c.strokeStyle = '#36709570';
    c.lineWidth = 5;
    c.stroke();
    c.strokeStyle = "#d4f9ffbf";
    c.lineWidth = 1.7;
    c.stroke();
    // Face is recessed into the living glass, with asymmetric reflective edges.
    c.beginPath();
    c.moveTo(159, 217);
    c.bezierCurveTo(177, 193, 208, 201, 255, 205);
    c.bezierCurveTo(296, 201, 335, 188, 354, 214);
    c.bezierCurveTo(384, 245, 365, 289, 338, 301);
    c.bezierCurveTo(304, 319, 201, 320, 172, 299);
    c.bezierCurveTo(146, 281, 141, 246, 159, 217);
    c.closePath();
    const face = c.createLinearGradient(170, 205, 345, 310);
    face.addColorStop(0, "#203c58");
    face.addColorStop(0.6, "#10283e");
    face.addColorStop(1, "#3a3e67");
    c.fillStyle = face;
    c.fill();
    c.strokeStyle = "#adf0ff9c";
    c.lineWidth = 2;
    c.stroke();
    c.beginPath();
    c.moveTo(154, 183);
    c.bezierCurveTo(182, 152, 215, 146, 244, 151);
    c.strokeStyle = "#ffffffbd";
    c.lineWidth = 6;
    c.lineCap = "round";
    c.stroke();
    c.beginPath();
    c.moveTo(151, 195);
    c.lineTo(146, 205);
    c.strokeStyle = "#ffffff8c";
    c.lineWidth = 4;
    c.stroke();
    // Two embedded gill facets and a tiny luminous heart in the abdomen.
    if (!clean) for (const side of [-1, 1]) {
      c.save();
      c.translate(256 + side * 113, 278);
      c.rotate(side * 0.3);
      c.fillStyle = "#b4f7ff99";
      c.fillRect(-3, -5, 6, 10);
      c.fillRect(side * 10 - 2, -3, 4, 6);
      c.restore();
    }
    if (style === 'cape') {
      // El corazón vivo se dibuja encima y completa el broche.
      c.beginPath(); c.arc(256, 345, 24, 0, Math.PI * 2);
      const clasp = c.createRadialGradient(249, 337, 2, 256, 345, 24);
      clasp.addColorStop(0, '#5d6fb8'); clasp.addColorStop(1, '#1b2352');
      c.shadowColor = accent; c.shadowBlur = 10 * resolution.body; c.fillStyle = clasp; c.fill(); c.shadowBlur = 0;
      c.strokeStyle = '#c9f6ffd9'; c.lineWidth = 2.5; c.stroke();
    } else if (style === 'sprite') {
      c.beginPath(); c.moveTo(231, 128); c.lineTo(256, 105); c.lineTo(281, 128);
      c.strokeStyle = '#fff9d8'; c.lineWidth = 6; c.lineJoin = 'round'; c.stroke();
      c.beginPath(); c.arc(256, 112, 9, 0, Math.PI * 2);
      c.fillStyle = accent; c.fill();
    } else if (style === 'bloom') {
      c.beginPath(); c.ellipse(174, 303, 16, 8, 0, 0, Math.PI * 2);
      c.ellipse(338, 303, 16, 8, 0, 0, Math.PI * 2);
      c.fillStyle = '#eea6cc88'; c.fill();
    } else if (style === 'orbit') {
      c.beginPath();
      c.roundRect(222, 338, 68, 15, 7);
      c.fillStyle = '#132c49';
      c.fill();
      for (let x = 231; x <= 276; x += 15) {
        c.fillStyle = accent;
        c.fillRect(x, 343, 8, 5);
      }
      c.beginPath();
      c.moveTo(137, 317); c.quadraticCurveTo(256, 380, 375, 317);
      c.strokeStyle = '#f2fbff88'; c.lineWidth = 3; c.stroke();
    } else if (style === 'cloud') {
      for (const x of [162, 350]) {
        c.beginPath(); c.ellipse(x, 297, 15, 7, 0, 0, Math.PI * 2);
        c.fillStyle = '#edaddb66'; c.fill();
      }
    }
  });
  const fin = detailPaint(...finSize(style), (c) => {
    if (isCreature(style)) { paintFin(c, style, 12 * resolution.details); return; }
    c.beginPath();
    if (style === 'bloom') {
      c.ellipse(76, 146, 45, 91, -0.17, 0, Math.PI * 2);
    } else if (style === 'sprite') {
      c.moveTo(76, 229); c.quadraticCurveTo(18, 139, 73, 75); c.quadraticCurveTo(130, 140, 76, 229); c.closePath();
    } else if (style === 'cloud') {
      c.moveTo(76, 239);
      c.bezierCurveTo(14, 195, 20, 104, 64, 94);
      c.bezierCurveTo(109, 81, 125, 189, 76, 239);
      c.closePath();
    } else if (style === 'orbit') {
      c.roundRect(65, 94, 18, 143, 9);
    } else if (clean) {
      c.moveTo(76, 239);
      c.bezierCurveTo(46, 208, 22, 178, 25, 134);
      c.bezierCurveTo(28, 94, 40, 66, 45, 36);
      c.bezierCurveTo(47, 26, 57, 25, 64, 33);
      c.bezierCurveTo(102, 76, 121, 124, 109, 172);
      c.bezierCurveTo(102, 200, 92, 219, 76, 239);
      c.closePath();
    } else {
    c.moveTo(76, 239);
    c.bezierCurveTo(50, 208, 20, 189, 26, 149);
    c.bezierCurveTo(29, 115, 66, 109, 44, 47);
    c.bezierCurveTo(42, 39, 49, 27, 58, 34);
    c.bezierCurveTo(102, 61, 119, 122, 106, 166);
    c.bezierCurveTo(100, 195, 90, 217, 76, 239);
    c.closePath();
    }
    const g = c.createLinearGradient(30, 40, 100, 236);
    const tones = style === 'cape' ? ['#efeaff', '#b9aef7', '#8f86e6', '#a79df0'] : style === 'nebula' ? ['#ffd3f2', '#c77bea', '#6f4fd0', '#3f3798'] : ['#e7e1ff', '#b3a6ed', accent, '#a0d2ec'];
    [0, .32, .65, 1].forEach((stop, i) => g.addColorStop(stop, tones[i]));
    c.shadowColor = accent;
    c.shadowBlur = 12 * resolution.details;
    c.fillStyle = g;
    c.fill();
    c.shadowBlur = 0;
    c.strokeStyle = '#497fa082'; c.lineWidth = 4; c.stroke();
    c.strokeStyle = "#edffffad";
    c.lineWidth = 1.5;
    c.stroke();
    if (style === 'orbit') {
      c.beginPath(); c.arc(74, 90, 25, 0, Math.PI * 2);
      c.fillStyle = '#e6ffff'; c.shadowColor = accent; c.shadowBlur = 16 * resolution.details;
      c.fill(); c.shadowBlur = 0;
      c.beginPath(); c.arc(74, 90, 13, 0, Math.PI * 2);
      c.fillStyle = accent; c.fill();
      return;
    }
    c.beginPath();
    c.moveTo(74, 217);
    c.bezierCurveTo(88, 157, 85, 107, 61, 59);
    c.strokeStyle = "#e5fcffa9";
    c.lineWidth = 3;
    c.stroke();
    c.beginPath();
    c.moveTo(78, 160);
    c.bezierCurveTo(60, 147, 49, 143, 43, 130);
    c.strokeStyle = "#e5fcff66";
    c.lineWidth = 2;
    c.stroke();
  });
  const arm = detailPaint(140, 130, (c) => {
    c.beginPath();
    if (style === 'sprite' || style === 'bloom') {
      c.moveTo(121, 43);
      c.bezierCurveTo(101, 30, 59, 32, 26, 55);
      c.quadraticCurveTo(14, 67, 29, 79);
      c.bezierCurveTo(63, 93, 103, 77, 121, 43);
      c.closePath();
    } else if (style === 'orbit') {
      c.roundRect(22, 35, 99, 49, 22);
    } else if (style === 'cloud') {
      c.ellipse(70, 62, 44, 30, -0.2, 0, Math.PI * 2);
    } else {
    c.moveTo(120, 40);
    c.bezierCurveTo(75, 28, 54, 25, 23, 56);
    c.bezierCurveTo(0, 80, 34, 103, 70, 84);
    c.bezierCurveTo(89, 74, 108, 70, 120, 40);
    c.closePath();
    }
    const g = c.createLinearGradient(20, 40, 110, 90);
    g.addColorStop(0, "#c9c4f8");
    g.addColorStop(0.5, "#c5f3fc");
    g.addColorStop(1, "#79bddb");
    c.fillStyle = g;
    c.fill();
    c.strokeStyle = "#e7ffff9c";
    c.lineWidth = 2;
    c.stroke();
  });
  const hand = detailPaint(90, 95, (c) => {
    const g = c.createLinearGradient(20, 16, 70, 82);
    g.addColorStop(0, '#ffffff');
    g.addColorStop(0.65, style === 'bloom' ? '#f3bfe2' : style === 'sprite' ? '#c5f5ff' : '#c7e8f6');
    g.addColorStop(1, accent);
    c.fillStyle = g;
    c.strokeStyle = '#f6ffffd9'; c.lineWidth = 2.5; c.lineJoin = 'round';
    c.beginPath();
    c.moveTo(67, 54); c.bezierCurveTo(64, 25, 50, 27, 45, 41);
    c.bezierCurveTo(38, 15, 25, 21, 27, 47);
    c.bezierCurveTo(17, 33, 8, 40, 16, 59);
    c.bezierCurveTo(22, 81, 52, 83, 67, 54); c.closePath();
    c.fill(); c.stroke();
    c.beginPath(); c.ellipse(40, 57, 12, 7, -0.2, 0, Math.PI * 2);
    c.fillStyle = '#ffffff88'; c.fill();
  });
  const leg = detailPaint(90, 140, (c) => {
    const g = c.createLinearGradient(38, 18, 53, 121);
    g.addColorStop(0, style === 'bloom' ? '#ffd9f0' : '#d4f5ff');
    g.addColorStop(1, style === 'orbit' ? '#7997bf' : '#a6b4e8');
    c.lineCap = 'round';
    c.strokeStyle = g; c.lineWidth = style === 'sprite' ? 25 : 30;
    c.beginPath(); c.moveTo(39, 18); c.quadraticCurveTo(42, 64, 45, 91); c.stroke();
    c.beginPath(); c.ellipse(55, 111, style === 'sprite' ? 31 : 35, 18, -0.12, 0, Math.PI * 2);
    c.fillStyle = g; c.fill(); c.strokeStyle = '#f3ffffbb'; c.lineWidth = 2; c.stroke();
  });
  const eye = facePaint(100, 120, (c) => {
    c.beginPath();
    c.moveTo(16, 58);
    c.bezierCurveTo(15, 18, 72, 11, 82, 46);
    c.bezierCurveTo(94, 88, 73, 106, 48, 104);
    c.bezierCurveTo(23, 104, 16, 85, 16, 58);
    c.closePath();
    const g = c.createLinearGradient(28, 24, 75, 104);
    g.addColorStop(0, "#f3ffff");
    g.addColorStop(0.48, "#a2f6ff");
    g.addColorStop(1, accent);
    c.shadowColor = accent;
    c.shadowBlur = 10 * resolution.face;
    c.fillStyle = g;
    c.fill();
    c.shadowBlur = 0;
    c.beginPath();
    c.ellipse(45, 94, 12, 3, -0.15, 0, Math.PI * 2);
    c.fillStyle = "#f0ffffb3";
    c.fill();
  });
  // Iris and highlights travel independently from the eye silhouette.
  const iris = facePaint(80, 96, (c) => {
    c.beginPath();
    c.ellipse(40, 48, 20, 28, -0.08, 0, Math.PI * 2);
    const gradient = c.createLinearGradient(27, 20, 52, 72);
    gradient.addColorStop(0, "#10182f");
    gradient.addColorStop(1, "#4b79b6");
    c.fillStyle = gradient;
    c.fill();
    c.strokeStyle = '#b7edff70'; c.lineWidth = 1.5; c.stroke();
    c.beginPath(); c.ellipse(42, 62, 12, 6, -.1, 0, Math.PI);
    c.strokeStyle = '#7dc9efaa'; c.lineWidth = 2; c.stroke();
    c.beginPath();
    c.ellipse(32, 29, 9, 12, 0.35, 0, Math.PI * 2);
    c.fillStyle = "#ffffff";
    c.fill();
    c.beginPath();
    c.arc(52, 59, 4, 0, Math.PI * 2);
    c.fillStyle = "#deffff";
    c.fill();
  });
  const glow = paint(128, 128, (c) => {
    const g = c.createRadialGradient(64, 64, 0, 64, 64, 64);
    g.addColorStop(0, "#bdf9ff85");
    g.addColorStop(0.3, accent + "40");
    g.addColorStop(1, accent + "00");
    c.fillStyle = g;
    c.fillRect(0, 0, 128, 128);
  });
  const shadow = paint(256, 96, (c) => {
    const g = c.createRadialGradient(128, 48, 0, 128, 48, 120);
    g.addColorStop(0, "#14385a55");
    g.addColorStop(0.5, "#1f4b6230");
    g.addColorStop(1, "#1f4b6200");
    c.save();
    c.translate(0, 31);
    c.scale(1, 0.36);
    c.fillStyle = g;
    c.fillRect(0, -50, 256, 200);
    c.restore();
  });
  const particle = paint(32, 32, (c) => {
    const g = c.createRadialGradient(16, 16, 0, 16, 16, 16);
    g.addColorStop(0, "#ffffff");
    g.addColorStop(0.15, "#d5fcff");
    g.addColorStop(0.35, accent + "7f");
    g.addColorStop(1, accent + "00");
    c.fillStyle = g;
    c.fillRect(0, 0, 32, 32);
  });
  const heart = detailPaint(64, 64, (c) => {
    c.beginPath(); c.moveTo(32, 22);
    c.bezierCurveTo(15, 5, 3, 29, 32, 49);
    c.bezierCurveTo(61, 29, 49, 5, 32, 22); c.closePath();
    const light = c.createLinearGradient(18, 12, 43, 48);
    light.addColorStop(0, '#f4ffff'); light.addColorStop(.5, '#c7f5ff'); light.addColorStop(1, '#96c7e9');
    c.shadowColor = accent; c.shadowBlur = 7; c.fillStyle = light; c.fill();
    c.shadowBlur = 0; c.strokeStyle = '#4c89a9aa'; c.lineWidth = 1.5; c.stroke();
    c.beginPath(); c.moveTo(19, 21); c.quadraticCurveTo(22, 16, 27, 22);
    c.strokeStyle = '#ffffffc9'; c.lineWidth = 2; c.lineCap = 'round'; c.stroke();
  });
  const tail = detailPaint(260, 260, c => paintTail(c, style, accent, 12 * resolution.details));
  const wing = detailPaint(200, 200, c => paintWing(c, style, 12 * resolution.details));
  return { tail, wing, body, fin, arm, hand, leg, eye, iris, glow, shadow, particle, heart };
}
