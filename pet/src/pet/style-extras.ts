import { Container, Graphics, Sprite, type Texture } from 'pixi.js';
import type { PetStyle } from '../../shared/types';

export interface ExtrasPose { t: number; motion: boolean; listening: boolean; sleeping: boolean; happy: boolean; voice: number; alpha: number }
const TILT = -0.12, RX = 172, RY = 34, SEGMENTS = 120;

/** Piezas sueltas de un estilo (manos, anillo, cola y alas), detrás y delante del cuerpo. */
export class StyleExtras {
  readonly back = new Container();
  readonly front = new Container();
  private readonly behind = new Graphics();
  private readonly ahead = new Graphics();
  private hands = [{ x: -150, y: 62 }, { x: 150, y: 56 }];
  private ripple = 0;
  private readonly tail = new Sprite();
  private readonly wings = [new Sprite(), new Sprite()];
  constructor() {
    this.back.addChild(...this.wings, this.tail, this.behind); this.front.addChild(this.ahead);
    this.tail.anchor.set(40 / 260, 200 / 260); 
    this.wings.forEach((wing, i) => { const side = i ? 1 : -1; wing.anchor.set(.1, .6); wing.position.set(side * 96, 6); wing.scale.set(side * .74, .74); });
  }
  setTextures(tex: { tail: Texture; wing: Texture }) { this.tail.texture = tex.tail; this.wings.forEach(wing => { wing.texture = tex.wing; }); }

  update(style: PetStyle, dt: number, pose: ExtrasPose) {
    this.behind.clear(); this.ahead.clear();
    this.back.alpha = this.front.alpha = pose.alpha;
    this.tail.visible = style === 'fox' || style === 'dragon';
    this.wings.forEach(wing => { wing.visible = style === 'dragon'; });
    // La cola de Dragoncita es más corta para que la gema no tape el ala.
    this.tail.position.set(style === 'dragon' ? 80 : 64, 104); this.tail.scale.set(style === 'dragon' ? .62 : .74);
    if (this.tail.visible) this.drawCreature(dt, pose);
    if (style === 'cape') this.drawHands(dt, pose);
    else if (style === 'nebula') this.drawRing(dt, pose);
  }
  private drawCreature(dt: number, { t, motion, listening, sleeping, happy }: ExtrasPose) {
    const ease = motion ? 1 - Math.exp(-7 * dt) : 1;
    const tail = (sleeping ? .3 : listening ? -.1 : 0) + (motion && !sleeping ? Math.sin(t * (happy ? 5.5 : 1.6)) * (happy ? .13 : .06) : 0);
    const wing = (sleeping ? .42 : listening ? -.2 : happy ? -.12 : 0) + (motion && !sleeping ? Math.sin(t * (happy ? 9 : 2.1)) * (happy ? .16 : .05) : 0);
    this.tail.rotation += (tail - this.tail.rotation) * ease;
    this.wings.forEach((sprite, i) => { const target = i ? wing : -wing; sprite.rotation += (target - sprite.rotation) * ease; });
  }
  private drawHands(dt: number, { t, motion, listening, sleeping, happy, voice }: ExtrasPose) {
    const targets = sleeping ? [[-26, 132], [26, 132]] : happy ? [[-154, 6], [154, 0]] : listening ? [[-150, 66], [152, -22]] : [[-150, 62], [150, 56]];
    const ease = motion ? 1 - Math.exp(-7 * dt) : 1;
    this.hands.forEach((hand, i) => {
      hand.x += (targets[i][0] - hand.x) * ease; hand.y += (targets[i][1] - hand.y) * ease;
      const x = hand.x, y = hand.y + (motion ? Math.sin(t * 1.7 + i * 1.4) * 4 - voice * 9 : 0), g = this.ahead;
      for (const [r, alpha] of [[25, .05], [21, .1], [18, .16]]) g.circle(x, y, r).fill({ color: 0xa9a0ff, alpha });
      g.circle(x, y, 15).fill({ color: 0xa79df0 });
      g.circle(x - 1.5, y - 2, 12.5).fill({ color: 0xcfc9ff, alpha: .75 });
      g.circle(x - 3, y - 4, 8.5).fill({ color: 0xf1f0ff, alpha: .7 });
      g.circle(x, y, 15).stroke({ color: 0xdcf6ff, width: 1.5, alpha: .8 });
      g.ellipse(x - 5, y - 7, 4, 2.5).fill({ color: 0xffffff, alpha: .9 });
    });
  }
  private drawRing(dt: number, { t, motion, listening, sleeping, voice }: ExtrasPose) {
    const target = motion ? (listening ? 1 : voice) : 0;
    this.ripple += (target - this.ripple) * (1 - Math.exp(-8 * dt));
    const point = (a: number) => {
      const wave = Math.sin(a * 12 + t * 9) * 5 * this.ripple, x = Math.cos(a) * RX, y = Math.sin(a) * RY + wave;
      return { x: x * Math.cos(TILT) - y * Math.sin(TILT), y: 104 + x * Math.sin(TILT) + y * Math.cos(TILT) };
    };
    const arc = (g: Graphics, from: number, dim: number) => {
      for (const [width, alpha] of [[12, .08], [7, .16], [3.2, .95]]) {
        for (let i = 0; i <= SEGMENTS; i++) { const p = point(from + Math.PI * i / SEGMENTS); if (i) g.lineTo(p.x, p.y); else g.moveTo(p.x, p.y); }
        g.stroke({ color: width > 4 ? 0xb99bff : 0xe6dcff, width, alpha: alpha * dim, cap: 'round', join: 'round' });
      }
    };
    const dim = sleeping ? .6 : 1;
    arc(this.behind, Math.PI, .55 * dim); arc(this.ahead, 0, dim);
    // La luna se mece por delante, siempre visible; quieta con animaciones reducidas.
    const p = point(.72 + (motion ? Math.sin(t * .5) * .38 : 0)), g = this.ahead;
    for (const [r, alpha] of [[17, .1], [13.5, .18]]) g.circle(p.x, p.y, r).fill({ color: 0xffc9e8, alpha });
    g.circle(p.x, p.y, 10).fill({ color: 0xd9a4e6 });
    g.circle(p.x - 2, p.y - 2.5, 7).fill({ color: 0xffe6f6, alpha: .8 });
    g.circle(p.x, p.y, 10).stroke({ color: 0xf6eeff, width: 1.2, alpha: .85 });
  }
}
