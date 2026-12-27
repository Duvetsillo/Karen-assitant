// Casa · Horizonte. Interfaz propia para Home Assistant, sin dependencias.
// Tarjetas oscuras en cuadrícula, métricas de color y ventanas de detalle.
// Color con sentido: lo encendido se llena de color, verde va bien, ámbar avisa. Solo datos reales.
const LUZ = 'switch.luz_habitacion_interruptor_1';
const ABANICO = 'switch.smart_switch_6231';
const YO = /^person\.(?!mami$)/;
const NEVERA = 'switch.smart_switch_d557';
const CAMARA = 'camera.blink_proxy_living_room';
const MOVIMIENTO = 'switch.blink_proxy_living_room_motion_detection';
const CLIMA = 'weather.forecast_casa';
const VISTAS = [['casa', 'Inicio'], ['sala', 'Sala'], ['balcon', 'Balcón'], ['familia', 'Familia'], ['sistema', 'Sistema'], ['karen', 'Karen']];

const el = (tag, cls, ...hijos) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  for (const h of hijos) if (h != null) n.append(h);
  return n;
};
const hora = (d, corto) => new Date(d).toLocaleTimeString('es-DO', corto ? { hour: 'numeric' } : { hour: 'numeric', minute: '2-digit' });
const dia = (d) => new Date(d).toDateString();
const vivo = (e) => e && !['unavailable', 'unknown'].includes(e.state);
const poner = (n, t) => { if (n.textContent !== t) n.textContent = t; };
const ver = (n, si) => { n.style.display = si ? '' : 'none'; };

// Cuánta noche hay según la altura del sol: funde las dos fotos de la portada.
const noche = (alt) => Math.min(1, Math.max(0, (3 - alt) / 10));
const icono = (n) => { const i = document.createElement('ha-icon'); i.setAttribute('icon', `mdi:${n}`); i.setAttribute('aria-hidden', 'true'); return i; };
const ICONOS = { casa: 'home-variant', sala: 'sofa', balcon: 'washing-machine', familia: 'map-marker', sistema: 'server', karen: 'creation' };

const deg = (a, b) => `linear-gradient(150deg,${a},${b})`;
const TONOS = { coral: deg('#CB4B36', '#9E2B48'), verde: deg('#17805A', '#0D5C4A'), azul: deg('#3A6FDC', '#3147B4'), turquesa: deg('#157E8C', '#14566F'), violeta: deg('#7355E0', '#5033AE'), rosa: deg('#C23E78', '#84286F'), ambar: deg('#AD6A0C', '#8A4310') };
const CIELOS = { 'clear-night': 'weather-night', cloudy: 'weather-cloudy', fog: 'weather-fog', lightning: 'weather-lightning', 'lightning-rainy': 'weather-lightning-rainy', partlycloudy: 'weather-partly-cloudy', pouring: 'weather-pouring', rainy: 'weather-rainy', sunny: 'weather-sunny', windy: 'weather-windy' };
const DIBUJOS = { datacenter: 'server', casa: 'server-network', karen: 'creation', pc: 'desktop-tower-monitor' };
const tiempo = (h) => (h == null ? '—' : h < 1 ? `${Math.max(1, Math.round(h * 60))} min` : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} días`);

const CSS = `
:host{display:block;--f:#07090D;--c1:#12151D;--c2:#1B202B;--c3:#262C3A;--t:#F2F4F8;--s:#A7AFBE;--r:rgba(200,212,240,.1);--ac:#939EFF;--act:#0C0F22;--sol:#FFB84D;--bien:#72DDA0;--mal:#FF9C80;--cian:#74CDEE;
 color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI Variable Display","Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:-.011em;color-scheme:dark;font-size:16px}
*{box-sizing:border-box}
button{font:inherit;letter-spacing:inherit;color:inherit;background:none;border:0;padding:0;margin:0;text-align:left;cursor:pointer;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
:is(button,input):focus-visible{outline:2px solid var(--ac);outline-offset:3px}
ha-icon{flex:none;--mdc-icon-size:22px;width:22px;height:22px;display:inline-flex}
small{font-size:13.5px;color:var(--s)}
h1,h2,p{margin:0}h2{font-size:18px;font-weight:600;letter-spacing:-.018em}
.app{min-height:100vh;min-height:100dvh;background:radial-gradient(900px 500px at 75% -120px,#141A2B,transparent),var(--f)}
.capa{container-type:inline-size;position:relative;max-width:1320px;margin:0 auto;padding:env(safe-area-inset-top) 14px calc(104px + env(safe-area-inset-bottom))}
.barra{display:flex;align-items:center;justify-content:space-between;height:64px}
.redondo{display:grid;place-items:center;width:46px;height:46px;border-radius:16px;background:var(--c1);border:1px solid var(--r)}
nav{position:fixed;z-index:5;inset:auto 10px calc(10px + env(safe-area-inset-bottom));display:flex;padding:6px;border-radius:26px;background:rgba(18,21,29,.92);border:1px solid var(--r);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
nav button{display:flex;flex:1;min-width:0;flex-direction:column;align-items:center;justify-content:center;gap:2px;height:52px;border-radius:20px;font-size:11.5px;font-weight:500;color:var(--s);transition:background .2s,color .2s}
nav button[aria-current=page]{background:var(--ac);color:var(--act)}
.reja{display:grid;grid-template-columns:minmax(0,1fr);gap:14px;align-items:start}
.pila{display:grid;gap:14px;min-width:0}
.tarjeta{position:relative;min-width:0;padding:20px;border-radius:28px;background:var(--c1);border:1px solid var(--r)}
.cab{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}
.cab>small{text-align:right}
.tit{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.tit h1{font-size:26px;line-height:1.15;font-weight:600;letter-spacing:-.028em}.tit small{display:block}
.ico{display:grid;place-items:center;flex:none;width:52px;height:52px;border-radius:18px;background:#272D4A;color:#B9C1FF}
.sub{margin:22px 0 10px;font-size:14px;color:var(--s);font-weight:400}
.portada{overflow:hidden;min-height:330px;padding:24px;display:flex;flex-direction:column;justify-content:space-between;gap:24px;isolation:isolate}
.portada>i{position:absolute;z-index:-1;inset:0;background:url(/local/casa/dia.webp) 60% 45%/cover}
.portada>i+i{background-image:url(/local/casa/noche.webp);opacity:var(--noche,0)}
.portada::after{content:"";position:absolute;z-index:-1;inset:0;background:linear-gradient(90deg,rgba(6,9,14,.72),rgba(6,9,14,.3) 70%),linear-gradient(0deg,rgba(6,9,14,.7),transparent 55%)}
.portada h1{margin:4px 0 8px;font-size:38px;line-height:1.08;font-weight:600;letter-spacing:-.035em}
.portada p{max-width:30em;font-size:17px;line-height:1.45;text-wrap:pretty}.portada small{font-size:15px;color:#E3E7EE}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{display:flex;align-items:center;gap:10px;padding:8px 15px 8px 9px;border-radius:19px;background:rgba(12,15,22,.62);border:1px solid rgba(220,230,255,.16);font-size:15px;font-weight:600;line-height:1.25}
.chip ha-icon{--mdc-icon-size:18px;width:34px;height:34px;align-items:center;justify-content:center;border-radius:50%;background:rgba(220,230,255,.13)}.chip small{display:block;font-size:12.5px;font-weight:400}
.clima{display:block;width:100%;background:linear-gradient(145deg,#33507F,#1D2A48 75%)}
.clima .cab{margin:0;align-items:flex-start}.clima b{display:block;font-size:46px;line-height:1.1;font-weight:600;letter-spacing:-.04em}.clima small{color:#CDD7EA}.clima ha-icon{--mdc-icon-size:48px;width:48px;height:48px}.clima .cab small{font-size:13px;line-height:1.35;display:block}
.horas{display:flex;justify-content:space-between;margin-top:16px;text-align:center;font-weight:600;font-size:15px}.horas small{display:block;font-weight:400;font-size:12.5px}
.modos{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px}
.modo{display:flex;align-items:center;gap:10px;min-height:58px;padding:8px 12px;border-radius:19px;background:var(--c2);font-weight:600;font-size:15px;transition:background .2s,color .2s}
.modo ha-icon{color:#B9C1FF}.modo:active,.modo.hecho{background:var(--ac);color:var(--act)}.modo.hecho ha-icon{color:inherit}
.aparatos{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.aparato{position:relative;display:flex;flex-direction:column;justify-content:space-between;min-height:142px;padding:14px;border-radius:22px;background:var(--c2);overflow:hidden;isolation:isolate}
.aparato::before{content:"";position:absolute;z-index:-1;inset:0;background:var(--g);opacity:0;transition:opacity .35s}
.aparato.on::before{opacity:1}
.aparato .abre{position:absolute;inset:0;border-radius:22px}.aparato .abre:focus-visible{outline-offset:-3px}
.aparato .arriba{display:flex;justify-content:space-between;align-items:center;min-height:42px}
.aparato .bola{display:grid;place-items:center;width:42px;height:42px;border-radius:50%;background:rgba(220,230,255,.09)}.aparato.on .bola{background:rgba(255,255,255,.2)}
.aparato strong{display:block;font-size:16.5px;font-weight:600}.aparato.on small{color:#fff}
.aparato.fuera{opacity:.62}.aparato.on.gira .bola ha-icon{animation:gira 2.6s linear infinite}
.llave{position:relative;z-index:1;width:64px;height:48px;margin:-3px -6px -3px 0;display:grid;place-items:center}
.llave i{position:relative;width:48px;height:28px;border-radius:14px;background:#343B4C;transition:background .25s}
.llave i::after{content:"";position:absolute;left:3px;top:3px;width:22px;height:22px;border-radius:50%;background:#fff;transition:transform .25s,background .25s}
.llave[aria-checked=true] i{background:#10142A}.llave[aria-checked=true] i::after{transform:translateX(20px);background:var(--ac)}.llave.espera i::after{animation:late .6s infinite alternate}
@keyframes late{to{opacity:.35}}@keyframes gira{to{transform:rotate(360deg)}}
.medidas{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.medida{container-type:inline-size;position:relative;min-height:102px;padding:13px 14px;border-radius:20px;background:var(--g,var(--c2));color:#fff;overflow:hidden}
.medida small{display:block;color:inherit;font-size:13.5px;max-width:calc(100% - 46px)}.medida small:last-of-type{max-width:none}.medida b{display:block;margin:3px 0 5px;font-size:23px;line-height:1.15;font-weight:600;letter-spacing:-.025em}
.medida svg,.medida ha-icon{position:absolute;right:12px;top:12px;width:44px;height:44px}.medida ha-icon{--mdc-icon-size:28px;align-items:center;justify-content:center}
.medida line{stroke:#fff;stroke-width:3;stroke-linecap:round;opacity:.3}.medida line.si{opacity:1}
.tablero{position:relative;max-width:330px;margin:0 auto}.tablero svg{display:block;width:100%;overflow:visible}
.tablero .marca{stroke:#8D96A8;stroke-width:2;stroke-linecap:round}.tablero .marca.gorda{stroke:var(--t);stroke-width:3.5}.tablero .marca.roja{stroke:#FF5A4A}
.tablero .num{fill:#C6CDDA;font-size:13px;font-weight:600;text-anchor:middle;dominant-baseline:central}.tablero .num.roja{fill:#FF8374}
.tablero .arco{fill:none;stroke:#FF5A4A;stroke-width:4;opacity:.75}.tablero .aguja{transform-origin:120px 120px;transition:transform 1.1s cubic-bezier(.3,1.35,.5,1)}.tablero .aguja path{fill:#FF5A4A}
.tablero .lectura{position:absolute;left:0;right:0;bottom:3%;text-align:center}.lectura b{display:block;font-size:34px;line-height:1.05;font-weight:600;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.leds{display:flex;justify-content:center;gap:6px;margin-bottom:10px}.leds i{width:15px;height:8px;border-radius:4px;background:#272D3A;transition:background .3s}.leds i.si{background:var(--k);box-shadow:0 0 10px -1px var(--k)}
.relojes{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px;text-align:center}.relojes div{padding:10px 4px;border-radius:16px;background:var(--c2)}.relojes b{display:block;font-size:19px;font-weight:600;font-variant-numeric:tabular-nums}.relojes .mal b{color:var(--mal)}
.arranque{display:grid;place-content:center;justify-items:center;gap:4px;width:148px;height:148px;margin:18px auto;border-radius:50%;background:radial-gradient(circle at 50% 35%,#3A1518,#1A0B0E);border:3px solid #FF5A4A;box-shadow:0 0 0 7px #1B202B,0 0 34px -6px #FF5A4A;font-size:14px;font-weight:700;text-align:center;line-height:1.2}
.arranque ha-icon{color:#FF8374;--mdc-icon-size:30px;width:30px;height:30px}.arranque:active{transform:scale(.96)}.arranque:disabled{animation:late .8s infinite alternate}
.dice{display:flex;align-items:flex-start;gap:9px;margin-top:12px}.dice ha-icon{color:#C3C9FF;--mdc-icon-size:19px;width:19px;height:24px}
@container(max-width:125px){.medida>:is(ha-icon,svg){display:none}.medida small{max-width:none}}
.aviso{display:flex;align-items:center;gap:14px;padding:13px 15px;border-radius:20px;background:#1C3029;margin-bottom:14px;line-height:1.35;font-weight:600}
.aviso ha-icon{width:42px;height:42px;align-items:center;justify-content:center;border-radius:50%;background:var(--bien);color:#08210F}.aviso small{display:block;font-weight:400;color:#C2CCC8}
.aviso.ojo{background:#382B22}.aviso.ojo ha-icon{background:var(--sol);color:#2B1A02}.aviso.ojo small{color:#D8CABD}
.maquina{display:block;width:100%;padding:16px;border-radius:22px;background:var(--c2)}.maquina+.maquina{margin-top:10px}
.maquina .quien{display:flex;align-items:center;gap:13px;margin-bottom:10px}.maquina .ico{width:44px;height:44px;border-radius:15px}
.maquina strong{display:block;font-size:16.5px;font-weight:600}.crece{flex:1;min-width:0;overflow-wrap:anywhere}
.luzita{flex:none;width:10px;height:10px;border-radius:50%;background:var(--bien);box-shadow:0 0 0 4px rgba(114,221,160,.16)}.luzita.no{background:#7A8293;box-shadow:none}.luzita.ojo{background:var(--sol);box-shadow:0 0 0 4px rgba(255,184,77,.16)}
.tira{display:grid;grid-template-columns:minmax(84px,auto) 1fr 46px;align-items:center;gap:12px;min-height:30px;font-size:14px;color:var(--s)}
.tira.ancha{grid-template-columns:minmax(0,1.1fr) 1fr 46px;min-height:42px}.tira.ancha span small{display:block}
.tira b{font-weight:600;text-align:right;color:var(--t);font-variant-numeric:tabular-nums}.tira.mal b{color:var(--mal)}
.tira div{height:6px;border-radius:3px;background:rgba(200,212,240,.1);overflow:hidden}.tira i{display:block;height:100%;border-radius:3px;background:var(--k,var(--ac));transition:width .6s}.tira.mal i{background:var(--mal)}
.fila{display:flex;align-items:center;gap:14px;width:100%;min-height:52px;padding:8px 0;font-size:15.5px;line-height:1.35}.fila+.fila{border-top:1px solid var(--r)}
.fila small{display:block}.fila>ha-icon{color:#B9C1FF}.fila .dato{display:flex;align-items:center;gap:9px;color:var(--s);text-align:right;font-variant-numeric:tabular-nums}.fila .dato.mal{color:var(--mal)}.fila .cuando{color:var(--ac);font-weight:600}.fila .dato{flex:none;max-width:55%}
.acciones{display:flex;flex-wrap:wrap;gap:9px;margin-top:16px}
.accion{display:inline-flex;align-items:center;gap:9px;min-height:46px;padding:0 18px;border-radius:23px;background:var(--c2);font-size:15px;font-weight:600;transition:background .2s}
.accion:active,.accion.hecho,.accion.fuerte{background:var(--ac);color:var(--act)}.accion:disabled{background:var(--c2);color:var(--s);cursor:default}
.nota{font-size:15px;line-height:1.5;color:var(--s)}
.fichas{display:flex;flex-wrap:wrap;gap:8px}.ficha{display:inline-flex;align-items:center;gap:9px;min-height:36px;padding:0 14px;border-radius:18px;background:var(--c2);font-size:14px}.ficha i{width:8px;height:8px;border-radius:50%;background:var(--bien)}.ficha.no{color:var(--s)}.ficha.no i{background:var(--mal)}
.camara{display:block;position:relative;width:100%;aspect-ratio:16/9;border-radius:20px;overflow:hidden;background:var(--c2)}.camara img{width:100%;height:100%;object-fit:cover;display:block}.camara+.nota{margin-top:10px}
.mapa{height:380px;border-radius:20px;overflow:hidden;isolation:isolate}.mapa>*{display:block;height:100%}
.charla{display:flex;flex-direction:column;align-items:flex-start;gap:10px;min-height:180px;justify-content:flex-end;font-size:16.5px;line-height:1.45}
.charla div{white-space:pre-wrap;overflow-wrap:anywhere;max-width:86%;padding:11px 16px;border-radius:21px 21px 21px 7px;background:var(--c2)}.charla .yo{align-self:flex-end;border-radius:21px 21px 7px 21px;background:var(--ac);color:var(--act)}.charla .mal{color:var(--mal)}.charla .guia{background:none;padding:0;color:var(--s)}
.escribe{display:flex;align-items:center;gap:10px;margin-top:16px;padding:5px 5px 5px 20px;border-radius:28px;background:var(--c2);border:1px solid var(--r);scroll-margin-bottom:100px}.escribe:focus-within{border-color:var(--ac)}
.escribe input{flex:1;min-width:0;height:46px;border:0;background:none;color:var(--t);font:inherit;font-size:17px;outline:0}.escribe input::placeholder{color:var(--s);opacity:1}
.enviar{display:grid;place-items:center;width:46px;height:46px;border-radius:50%;background:var(--ac);color:var(--act)}
dialog{width:min(460px,calc(100vw - 20px));max-height:min(860px,calc(100dvh - 40px));margin:auto;padding:20px;border:1px solid rgba(200,212,240,.16);border-radius:30px;background:var(--c1);color:var(--t);overflow:auto;overscroll-behavior:contain}
dialog::backdrop{background:rgba(3,4,8,.74)}dialog[open]{animation:sube .24s cubic-bezier(.2,.8,.2,1)}@keyframes sube{from{opacity:0;transform:translateY(18px)}}
dialog .tit h1{font-size:21px}dialog .redondo{border-radius:50%;background:var(--c2);border:0}dialog .redondo.on{background:var(--ac);color:var(--act)}
.dia24{position:relative;height:34px;border-radius:12px;background:var(--c2);overflow:hidden}.dia24 i{position:absolute;top:0;bottom:0;background:var(--ac)}.ejes{display:flex;justify-content:space-between;margin-top:6px}
@container(min-width:620px){.aparatos{grid-template-columns:repeat(3,1fr)}.medidas.cuatro{grid-template-columns:repeat(4,1fr)}.portada h1{font-size:50px}.reja.dos{grid-template-columns:repeat(2,minmax(0,1fr))}.reja.dos>.ancho{grid-column:1/-1}.reja>.pila.par{grid-template-columns:1fr 1fr}.mapa{height:480px}}
@container(min-width:840px){.reja{grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;align-items:stretch}.reja.dos{grid-template-columns:repeat(3,minmax(0,1fr));align-items:start}.reja.dos>.ancho,.reja>.ancho{grid-column:span 2}.reja>.pila.par{grid-template-columns:1fr}.pila{gap:18px;align-content:start}.tarjeta{padding:22px}.reja>.pila>.crecer{height:100%}.lleno{display:flex;flex-direction:column}.lleno .aparatos{flex:1;grid-auto-rows:1fr}}
@media(min-width:760px){.capa{padding-left:24px;padding-right:24px;padding-bottom:40px}
 nav{position:absolute;inset:calc(8px + env(safe-area-inset-top)) 0 auto;width:max-content;margin:0 auto;padding:4px;border-radius:25px}nav button{flex:none;flex-direction:row;gap:0;height:40px;padding:0 16px;font-size:14.5px}nav ha-icon{display:none}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
`;

class CasaHorizonte extends HTMLElement {
  setConfig(config) { this._config = config; }
  getCardSize() { return 12; }

  connectedCallback() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: 'open' });
      this._charla = []; this._horas = []; this._agenda = null;
      this._armar();
    }
    this._ocultarCabecera();
    this._tic = setInterval(() => this._pintar(), 10000);
    this._alVolver = () => { if (!document.hidden) { this._pintar(); this._cargarAgenda(); } };
    document.addEventListener('visibilitychange', this._alVolver);
    this._alHash = () => this._ir(location.hash.slice(1), true);
    window.addEventListener('hashchange', this._alHash);
    if (this._hass) this._conectar();
  }

  disconnectedCallback() {
    clearInterval(this._tic); clearInterval(this._ticAgenda);
    document.removeEventListener('visibilitychange', this._alVolver);
    window.removeEventListener('hashchange', this._alHash);
    this._estilo?.remove(); this._bajaClima?.then((f) => f()).catch(() => {}); this._bajaClima = null;
  }

  set hass(h) {
    const antes = this._hass; this._hass = h;
    if (!this.shadowRoot) return;
    if (!antes) this._ir(this._vista, true);
    if (!this._bajaClima) this._conectar();
    if (!antes || antes.states !== h.states) this._pintar();
  }

  // La barra propia sustituye a la de Home Assistant; con ?edit=1 vuelve la original.
  _ocultarCabecera() {
    let raiz = this;
    while (raiz && raiz.localName !== 'hui-root') raiz = raiz.assignedSlot || raiz.parentNode || raiz.host;
    if (!raiz || location.search.includes('edit')) return;
    this._estilo = el('style');
    this._estilo.textContent = '.header{display:none!important}#view,hui-view-container{padding-top:0!important;margin-top:0!important}';
    raiz.shadowRoot.append(this._estilo);
  }

  _conectar() {
    this._bajaClima = this._hass.connection.subscribeMessage((m) => { this._horas = m.forecast || []; this._pintar(); },
      { type: 'weather/subscribe_forecast', forecast_type: 'hourly', entity_id: CLIMA });
    this._bajaClima.catch(() => {});
    this._cargarAgenda(); clearInterval(this._ticAgenda);
    this._ticAgenda = setInterval(() => this._cargarAgenda(), 600000);
  }

  // Un patrón busca la entidad por su forma, para no escribir aquí el nombre del dueño.
  _id(id) { return id instanceof RegExp ? Object.keys(this._hass?.states || {}).find((k) => id.test(k)) : id; }
  _e(id) { return this._hass?.states[this._id(id)]; }
  _quien() { const n = this._e(YO)?.attributes.friendly_name?.split(' ')[0]; return n ? `, ${n}` : ''; }
  _llamar(id, servicio) { return this._hass.callService(id.split('.')[0], servicio, { entity_id: id }); }
  _detalle(id) { this.dispatchEvent(new CustomEvent('hass-more-info', { detail: { entityId: this._id(id) }, bubbles: true, composed: true })); }
  _navegar(ruta) { history.pushState(null, '', ruta); window.dispatchEvent(new CustomEvent('location-changed')); }

  _armar() {
    const st = el('style'); st.textContent = CSS;
    const menu = el('button', 'redondo', icono('menu')); menu.setAttribute('aria-label', 'Abrir el menú de Home Assistant');
    menu.onclick = () => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true }));
    const busca = el('button', 'redondo', icono('creation')); busca.setAttribute('aria-label', 'Hablar con Karen'); busca.onclick = () => this._ir('karen');
    this._cuerpo = el('main'); this._nav = el('nav'); this._nav.setAttribute('aria-label', 'Secciones'); this._hojaEl = el('dialog');
    this._hojaEl.onclick = (e) => { if (e.target === this._hojaEl) this._hojaEl.close(); }; this._hojaEl.onclose = () => { this._pintaHoja = []; };
    for (const [id, nombre] of VISTAS) { const b = el('button', '', icono(ICONOS[id]), nombre); b.dataset.id = id; b.onclick = () => this._ir(id); this._nav.append(b); }
    this.shadowRoot.append(st, el('div', 'app', el('div', 'capa', el('div', 'barra', menu, busca), this._cuerpo), this._nav), this._hojaEl);
    this._ir(location.hash.slice(1), true);
  }

  _ir(id, sinHistoria) {
    if (!VISTAS.some((v) => v[0] === id)) id = 'casa';
    if (!sinHistoria) history.replaceState(history.state, '', `#${id}`);
    this._vista = id; this._pinta = []; this._cajaAgenda = null; if (this._hojaEl.open) this._hojaEl.close();
    for (const b of this._nav.children) { if (b.dataset.id === id) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); }
    const v = el('div', 'vista'); this[`_v_${id}`](v); this._cuerpo.replaceChildren(v);
    window.scrollTo(0, 0); this._pintarAgenda(); this._pintar();
  }

  _pintar() {
    if (!this._hass || !this._pinta) return;
    const alt = this._e('sun.sun')?.attributes.elevation; if (alt != null) this.style.setProperty('--noche', noche(alt).toFixed(2));
    for (const f of [...this._pinta, ...(this._pintaHoja || [])]) { try { f(); } catch (e) { console.warn('casa-horizonte', e); } }
  }

  // ---- Piezas ----
  _cab(titulo, der) { return el('div', 'cab', el('h2', '', titulo), der); }
  _tit(ic, titulo, arriba, abajo, ...mas) { return el('div', 'tit', el('span', 'ico', icono(ic)), el('div', 'crece', arriba && el('small', '', arriba), el('h1', '', titulo), abajo), ...mas); }
  _icono(n, nombre) { if (n.getAttribute('icon') !== `mdi:${nombre}`) n.setAttribute('icon', `mdi:${nombre}`); }

  // Métrica de color. leer() devuelve { valor, pie, nivel (0-100), g } o nada si no hay dato.
  _medida(nombre, leer, dibujo) {
    const b = el('b'); const pie = el('small'); const ns = 'http://www.w3.org/2000/svg'; let marcas = [];
    const caja = el('div', 'medida', el('small', '', nombre), b, pie);
    if (dibujo) caja.append(icono(dibujo)); else {
      const s = document.createElementNS(ns, 'svg'); s.setAttribute('viewBox', '0 0 60 60'); s.setAttribute('aria-hidden', 'true');
      marcas = Array.from({ length: 19 }, (_, i) => { const a = ((135 + i * 15) * Math.PI) / 180; const l = document.createElementNS(ns, 'line'); for (const [k, r] of [['1', 19], ['2', 26]]) { l.setAttribute(`x${k}`, (30 + r * Math.cos(a)).toFixed(1)); l.setAttribute(`y${k}`, (30 + r * Math.sin(a)).toFixed(1)); } s.append(l); return l; });
      caja.append(s);
    }
    this._pinta.push(() => { const r = leer(); ver(caja, r); if (!r) return; poner(b, r.valor); poner(pie, r.pie || ''); caja.style.setProperty('--g', r.g ? TONOS[r.g] : ''); marcas.forEach((l, i) => l.classList.toggle('si', i < Math.round(((r.nivel || 0) / 100) * 19))); });
    return caja;
  }

  _tira(nombre, p, color, sub, tope = 90) {
    const i = el('i'); i.style.width = `${Math.min(100, p || 0)}%`; if (color) i.style.setProperty('--k', color);
    return el('div', `tira${sub != null ? ' ancha' : ''}${p >= tope ? ' mal' : ''}`, el('span', '', nombre, sub ? el('small', '', sub) : null), el('div', '', i), el('b', '', `${Math.round(p || 0)} %`));
  }

  _llave(id, nombre) {
    const b = el('button', 'llave', el('i')); b.setAttribute('role', 'switch'); b.setAttribute('aria-label', nombre);
    b.onclick = async () => { if (b._ocupado) return; b._ocupado = true; b.classList.add('espera'); try { await this._llamar(id, this._e(id)?.state === 'on' ? 'turn_off' : 'turn_on'); } catch (_) { b._fallo = Date.now(); } b._ocupado = false; b.classList.remove('espera'); this._pintar(); };
    this._pinta.push(() => { const e = this._e(id); b.style.visibility = vivo(e) ? '' : 'hidden'; b.setAttribute('aria-checked', String(e?.state === 'on')); });
    return b;
  }

  // Ficha de aparato: el interruptor enciende; el resto abre los detalles.
  _aparato(a) {
    const bola = icono(a.icono); const st = el('small'); const abre = el('button', 'abre'); abre.setAttribute('aria-label', `Detalles de ${a.nombre}`); abre.onclick = a.abrir || (() => this._hojaAparato(a));
    const llave = a.fijo ? null : this._llave(a.id, a.nombre); const c = el('div', `aparato${a.icono === 'fan' ? ' gira' : ''}`, abre, el('div', 'arriba', el('span', 'bola', bola), llave), el('div', '', el('strong', '', a.nombre), st)); c.style.setProperty('--g', TONOS[a.g]);
    this._pinta.push(() => { const r = a.leer ? a.leer() : null; const e = this._e(a.id); const on = r ? r.on : e?.state === 'on'; const hay = r ? r.hay : vivo(e);
      c.classList.toggle('on', !!(hay && on)); c.classList.toggle('fuera', !hay); poner(st, !hay ? (r?.texto || 'Sin conexión') : llave && Date.now() - (llave._fallo || 0) < 4000 ? 'No respondió' : r?.texto || `${on ? 'Encendid' : 'Apagad'}${a.fin || 'o'}, ${a.sitio}`); });
    return c;
  }

  _fila(nombre, leer, alTocar, dibujo) {
    const sub = el('small'); const luz = el('i', 'luzita'); const txt = el('span'); const dato = el('span', 'dato', txt, luz); const f = el(alTocar ? 'button' : 'div', 'fila', dibujo ? icono(dibujo) : null, el('span', 'crece', nombre, sub), dato); if (alTocar) f.onclick = alTocar;
    this._pinta.push(() => { const r = leer(); ver(f, r); if (!r) return; poner(txt, r.dato || ''); poner(sub, r.sub || ''); ver(sub, r.sub); ver(luz, r.luz); luz.className = `luzita ${r.luz === 'si' ? '' : r.luz || ''}`; dato.classList.toggle('mal', !!r.mal); });
    return f;
  }

  _accion(id, nombre, servicio, dibujo, cls = 'accion') {
    const t = el('span', '', nombre); const b = el('button', cls, dibujo ? icono(dibujo) : null, t);
    b.onclick = async () => { let x = 'Hecho'; try { await this._llamar(id, servicio); b.classList.add('hecho'); } catch (_) { x = 'No respondió'; } poner(t, x); setTimeout(() => { b.classList.remove('hecho'); poner(t, nombre); }, 1500); };
    this._pinta.push(() => { const e = this._e(id); ver(b, e && e.state !== 'unavailable'); });
    return b;
  }

  // ---- Ventanas de detalle ----
  _hoja(ic, titulo, sub, construir, extra) {
    const antes = this._pinta; this._pinta = []; const cierra = el('button', 'redondo', icono('close')); cierra.setAttribute('aria-label', 'Cerrar'); cierra.onclick = () => this._hojaEl.close();
    try { this._hojaEl.replaceChildren(this._tit(ic, titulo, sub, null, extra?.(), cierra), ...construir()); this._pintaHoja = this._pinta; } finally { this._pinta = antes; }
    this._hojaEl.setAttribute('aria-label', titulo); this._pintar(); if (!this._hojaEl.open) this._hojaEl.showModal(); this._hojaEl.scrollTop = 0;
  }

  _hojaAparato(a) {
    let tramos; const barra = el('div', 'dia24'); barra.setAttribute('role', 'img'); const ini = Date.now() - 864e5;
    const dura = (ms) => { const m = Math.round(ms / 60000); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`; };
    const boton = () => { const b = el('button', 'redondo', icono('power')); b.setAttribute('aria-label', `Encender o apagar ${a.nombre}`); b.onclick = async () => { b.disabled = true; try { await this._llamar(a.id, this._e(a.id)?.state === 'on' ? 'turn_off' : 'turn_on'); } catch (_) { /* el estado lo dice */ } b.disabled = false; };
      this._pinta.push(() => { const e = this._e(a.id); ver(b, vivo(e)); b.classList.toggle('on', e?.state === 'on'); }); return b; };
    this._hoja(a.icono, a.nombre, a.sitio, () => [el('div', 'medidas',
      this._medida('Ahora', () => { const e = this._e(a.id); return { valor: vivo(e) ? `${e.state === 'on' ? 'Encendid' : 'Apagad'}${a.fin || 'o'}` : 'Sin conexión', g: e?.state === 'on' ? a.g : '' }; }, a.icono),
      this._medida('Encendido en 24 h', () => { if (!tramos) return { valor: '…' }; const t = tramos.reduce((x, [d, h]) => x + h - d, 0); return { valor: dura(t), nivel: t / 864e3, g: 'azul' }; })),
    el('p', 'sub', 'Últimas 24 horas'), barra, el('div', 'ejes', el('small', '', `Ayer, ${hora(ini)}`), el('small', '', 'Ahora')),
    el('div', 'acciones', (() => { const b = el('button', 'accion', icono('chart-line'), 'Historial completo'); b.onclick = () => { this._hojaEl.close(); this._detalle(a.id); }; return b; })())], a.fijo ? null : boton);
    this._hass.callApi('GET', `history/period/${new Date(ini).toISOString()}?filter_entity_id=${a.id}&minimal_response&no_attributes`).then((r) => {
      const x = r[0] || []; tramos = x.flatMap((e, i) => (e.state === 'on' ? [[Math.max(ini, Date.parse(e.last_changed)), i + 1 < x.length ? Date.parse(x[i + 1].last_changed) : Date.now()]] : []));
      barra.replaceChildren(...tramos.map(([d, h]) => { const i = el('i'); i.style.cssText = `left:${(d - ini) / 864e3}%;width:${(h - d) / 864e3}%`; return i; })); this._pintar(); }).catch(() => { tramos = null; });
  }

  // ---- Lavadora: se reconoce sola cuando la integración Midea la añade ----
  _lavadora() {
    const ids = Object.values(this._hass?.entities || {}).filter((x) => x.platform === 'midea');
    if (!ids.length) return null;
    const de = (clave) => { const x = ids.find((i) => i.translation_key === clave); const e = x && this._e(x.entity_id); return vivo(e) ? e : null; };
    const st = de('status')?.state; const lavando = st === 'start' || de('running')?.state === 'on';
    // Midea da la hora de fin; parada sigue dando una, que no significa nada.
    const fin = new Date(de('time_remaining')?.state || NaN); const min = lavando && fin > Date.now() ? Math.round((fin - Date.now()) / 60000) : 0;
    const fase = { spin: 'Centrifugando', hi_speed_spin: 'Centrifugando', rinse: 'Enjuagando', wash: 'Lavando', pre_wash: 'Prelavando', dry: 'Secando', weight: 'Pesando la ropa' }[de('wash_progress')?.state] || 'Lavando';
    const texto = lavando ? fase : { idle: 'Libre', standby: 'En espera', pause: 'En pausa', end: 'Terminó', fault: 'Tiene un fallo', delay: 'Programada' }[st] || (ids.some((i) => vivo(this._e(i.entity_id))) ? 'En reposo' : 'Sin conexión');
    return { ids, de, min, fin, lavando, texto, mal: st === 'fault' };
  }

  // ---- Casa ----
  _frase() {
    const ahora = new Date(); const h = ahora.getHours(); const s = [];
    const prox = this._horas.slice(0, 10); const pico = prox.reduce((m, x) => ((x.precipitation || 0) > (m?.precipitation || 0) ? x : m), null); const mm = pico?.precipitation || 0;
    if (this._e('binary_sensor.docsis_estado_wan')?.state === 'off') s.push('No hay internet.');
    if (prox.length) s.push(mm >= 1 ? `Llueve hacia las ${hora(pico.datetime, true)}, lleva sombrilla.` : mm >= 0.1 ? `Quizá llovizne hacia las ${hora(pico.datetime, true)}.` : 'No se espera lluvia.');
    const cita = (this._agenda || []).find((e) => !e.todo && e.d > ahora && dia(e.d) === dia(ahora));
    if (cita) s.push(`A las ${hora(cita.d)}, ${cita.t}.`);
    const lav = this._lavadora(); if (lav?.min) s.push(`A la lavadora le quedan ${lav.min} min.`);
    return [h < 5 || h >= 19 ? `Buenas noches${this._quien()}. ` : h < 12 ? `Buenos días${this._quien()}. ` : `Buenas tardes${this._quien()}. `, s.join(' ')];
  }

  _luces() { return [{ id: LUZ, nombre: 'Luz', sitio: 'Cuarto', fin: 'a', icono: 'lightbulb', g: 'ambar' }, { id: ABANICO, nombre: 'Abanico', sitio: 'Cuarto', icono: 'fan', g: 'azul' },
    { id: 'switch.smart_switch_dd5a', nombre: 'Cargador', sitio: 'Escritorio', icono: 'power-plug', g: 'verde' }, { id: 'switch.smart_switch_1a83', nombre: 'Air fryer', sitio: 'Cocina', icono: 'pot-steam', g: 'coral' },
    { id: 'lavadora', nombre: 'Lavadora', icono: 'washing-machine', g: 'turquesa', fijo: true, abrir: () => this._ir('balcon'), leer: () => { const l = this._lavadora(); return { hay: !!l && l.texto !== 'Sin conexión', on: l?.lavando, texto: l ? (l.min ? `${l.texto}, ${l.min} min` : l.texto === 'Sin conexión' ? 'Apagada, Balcón' : `${l.texto}, Balcón`) : 'Sin conectar' }; } },
    { id: NEVERA, nombre: 'Nevera', sitio: 'Cocina', icono: 'fridge', g: 'violeta', fijo: true, leer: () => { const e = this._e(NEVERA); return { hay: vivo(e), on: e?.state === 'on', texto: vivo(e) ? (e.state === 'on' ? 'Con corriente' : 'Sin corriente') : 'Sin conexión' }; } }]; }

  _tarjetaClima() {
    const t = el('b'); const d = el('small'); const mas = el('small'); const ic = icono('weather-partly-cloudy'); const hs = el('div', 'horas'); const c = el('button', 'tarjeta clima', el('div', 'cab', el('div', '', d, t, mas), ic), hs); c.onclick = () => this._detalle(CLIMA); let firma;
    this._pinta.push(() => { const e = this._e(CLIMA); ver(c, vivo(e)); if (!vivo(e)) return; const a = e.attributes; poner(t, `${Math.round(a.temperature)}°`); poner(d, `Afuera, ${(this._hass.formatEntityState?.(e) || e.state).toLowerCase()}`);
      const v = a.wind_speed_unit === 'mph' ? a.wind_speed * 1.609 : a.wind_speed; poner(mas, `Humedad ${Math.round(a.humidity)} %, viento ${Math.round(v)} km/h`); this._icono(ic, CIELOS[e.state] || 'weather-cloudy');
      const f = this._horas[0]?.datetime; if (f === firma) return; firma = f; hs.replaceChildren(...this._horas.filter((x) => new Date(x.datetime) > Date.now()).filter((_, i) => i % 3 === 0).slice(0, 5).map((x) => el('span', '', el('small', '', hora(x.datetime, true)), `${Math.round(x.temperature)}°`))); });
    return c;
  }

  _tarjetaCamara() {
    const img = el('img'); img.alt = 'Última imagen de la cámara de la sala'; const pie = el('p', 'nota'); const cam = el('button', 'camara', img); const cual = () => [CAMARA, 'camera.living_room'].map((x) => this._e(x)).find((e) => vivo(e) && e.attributes.entity_picture);
    cam.onclick = () => this._detalle(cual()?.entity_id || CAMARA); img.onerror = () => { img.style.visibility = 'hidden'; }; img.onload = () => { img.style.visibility = ''; };
    this._pinta.push(() => { const e = cual(); if (!e) { img.style.visibility = 'hidden'; poner(pie, 'La cámara no está conectada.'); return; } const u = e.attributes.entity_picture;
      const k = String(e.attributes.snapshot_id || e.last_updated); if (img.dataset.k !== u + k) { img.dataset.k = u + k; img.src = `${u}${u.includes('?') ? '&' : '?'}t=${encodeURIComponent(k)}`; }
      const d = new Date(e.attributes.snapshot_taken || NaN); poner(pie, Number.isNaN(+d) ? 'Última imagen guardada' : `${dia(d) === dia(new Date()) ? 'Hoy' : d.toLocaleDateString('es-DO', { day: 'numeric', month: 'long' })}, ${hora(d)}`); });
    return [cam, pie];
  }

  _vigila() { return ['switch.living_room_deteccion_de_movimiento_de_la_camara', MOVIMIENTO].map((x) => this._e(x)).find(vivo); }
  _todosAvisos(ms) { const a = this._avisos(ms); if (this._e('binary_sensor.living_room_bateria')?.state === 'on') a.push('La cámara tiene la batería baja.'); const fuera = [LUZ, ABANICO, NEVERA].filter((x) => !vivo(this._e(x))).length; if (fuera === 3) a.unshift('La luz, el abanico y la nevera no tienen conexión.'); if (this._e('binary_sensor.docsis_estado_wan')?.state === 'off') a.unshift('No hay internet.'); return a; }
  _aviso() {
    const ic = icono('check'); const t = document.createTextNode(''); const s = el('small'); const c = el('div', 'aviso', ic, el('div', '', t, s));
    this._pinta.push(() => { const ms = this._maquinas(); const a = this._todosAvisos(ms); c.classList.toggle('ojo', a.length > 0); this._icono(ic, a.length ? 'alert' : 'check'); const x = a[0] || 'Todo en orden'; if (t.data !== x) t.data = x; poner(s, a.length > 1 ? a.slice(1, 3).join(' ') : `${ms.filter((m) => m.on || m.muda).length} de ${ms.length} máquinas encendidas`); });
    return c;
  }

  // Lo que diría Karen: corta, con algo de humor y siempre por algo que está pasando.
  _dice() {
    const d = new Date(); const h = d.getHours(); const pc = this._maquinas().find((m) => m.id === 'pc'); const una = (...x) => x[d.getDate() % x.length]; const g = pc.on ? pc.gpu : null;
    if (g?.uso >= 75) return h < 5 ? 'La gráfica va a fondo y ya es tarde. La última y a boxes.' : una('La gráfica va a fondo. Concéntrate, que esa es tuya.', 'Pie a fondo. Yo vigilo la casa.');
    if (g?.temp >= 82) return 'La gráfica está ardiendo. Dale un respiro.';
    if (h < 5) return pc.on ? una('Todavía despierto. La PC no se va a ir, tú sí deberías dormir.', 'Una más, dijiste. Hace rato.') : 'Todo apagado y en calma. A dormir.';
    if (h < 12) return una('Arranca con calma, que el día es largo.', 'Primero café, luego el mundo.', 'Día nuevo, vuelta nueva.');
    if (h < 19) return una('Vas a media carrera. Mantén el ritmo.', 'Lo que adelantes ahora no te persigue esta noche.');
    return pc.on ? una('Ya cumpliste. Te toca una partida.', 'Buena hora para poner música y desconectar.') : una('La PC está fría. Si quieres, la arrancamos.', 'Noche tranquila. Pon algo de música.');
  }

  // Tu PC como el cuadro de un coche: aguja, la gráfica; luces de cambio, el procesador.
  _tablero() {
    const pc = () => this._maquinas().find((m) => m.id === 'pc'); const P = (r, a) => { const x = (a * Math.PI) / 180; return `${(120 + r * Math.cos(x)).toFixed(1)} ${(120 + r * Math.sin(x)).toFixed(1)}`; }; const ang = (p) => 150 + p * 2.4;
    let g = `<path class="arco" d="M${P(108, ang(85))}A108 108 0 0 1 ${P(108, ang(100))}"/>`;
    for (let i = 0; i <= 50; i += 1) { const gorda = i % 5 === 0; const roja = i >= 43 ? ' roja' : ''; g += `<path class="marca${gorda ? ' gorda' : ''}${roja}" d="M${P(gorda ? 88 : 94, ang(i * 2))}L${P(101, ang(i * 2))}"/>`; if (gorda) { const [x, y] = P(73, ang(i * 2)).split(' '); g += `<text class="num${roja}" x="${x}" y="${y}">${i / 5}</text>`; } }
    const caja = el('div', 'tablero'); caja.innerHTML = `<svg viewBox="8 8 224 200" aria-hidden="true">${g}<g class="aguja"><path d="M112 117.5L206 119.2L206 120.8L112 122.5Z"/></g><circle cx="120" cy="120" r="11" fill="#262C3A" stroke="#4A5264" stroke-width="2"/></svg>`;
    const aguja = caja.querySelector('.aguja'); const n = el('b'); const s = el('small'); caja.append(el('div', 'lectura', n, s));
    const leds = el('div', 'leds', ...Array.from({ length: 10 }, (_, i) => { const x = el('i'); x.style.setProperty('--k', i < 5 ? '#4FD98A' : i < 8 ? '#FFB84D' : '#FF5A4A'); return x; })); leds.setAttribute('role', 'img');
    const reloj = (t, leer) => { const b = el('b'); const d = el('div', '', b, el('small', '', t)); this._pinta.push(() => { const m = pc(); const r = m.on && leer(m); poner(b, r ? r[0] : '—'); d.classList.toggle('mal', !!(r && r[1])); }); return d; };
    const vivoP = el('div', '', leds, caja, el('div', 'relojes', reloj('Temperatura', (m) => m.gpu && [`${m.gpu.temp}°`, m.gpu.temp >= 82]), reloj('Memoria', (m) => [`${Math.round(m.ram)} %`, m.ram >= 90]), reloj('Disco C', (m) => { const d = m.espacio.find((x) => x.nombre === 'Disco C'); return d && [`${Math.round(d.uso)} %`, d.uso >= 90]; })));
    const txt = el('span'); const start = el('button', 'arranque', icono('power'), txt); let desde = 0; const nota = el('p', 'nota'); nota.style.textAlign = 'center';
    start.onclick = async () => { desde = Date.now(); this._pintar(); try { await this._llamar('button.encender_pc', 'press'); } catch (_) { desde = 0; poner(nota, 'No respondió. Prueba otra vez.'); } };
    this._pinta.push(() => { const m = pc(); if (m.on || m.muda) desde = 0; const va = Date.now() - desde < 180000; ver(vivoP, m.on); ver(start, !m.on && !m.muda); ver(nota, !m.on); start.disabled = va; poner(txt, va ? 'Arrancando' : 'Arrancar'); if (m.muda) poner(nota, 'Encendida, pero aún sin datos.'); else if (va) poner(nota, 'Dale un par de minutos.'); else if (!nota.textContent.startsWith('No resp')) poner(nota, 'Motor apagado');
      const u = m.on ? m.gpu?.uso || 0 : 0; aguja.style.transform = `rotate(${ang(u)}deg)`; poner(n, `${u} %`); poner(s, m.gpu?.nombre || 'Gráfica'); const k = m.on ? Math.round((m.cpu || 0) / 10) : 0; [...leds.children].forEach((x, i) => x.classList.toggle('si', i < k)); leds.setAttribute('aria-label', `Procesador ${Math.round(m.cpu || 0)} %`); });
    return [vivoP, start, nota];
  }

  // ---- Inicio ----
  _v_casa(v) {
    const fecha = el('small'); const saludo = el('h1'); const resto = el('p'); this._pinta.push(() => { const [a, b] = this._frase(); poner(saludo, a.trim().replace(/\.$/, '')); poner(resto, b); const f = new Date().toLocaleDateString('es-DO', { weekday: 'long', day: 'numeric', month: 'long' }); poner(fecha, f[0].toUpperCase() + f.slice(1)); });
    const dice = el('span'); this._pinta.push(() => poner(dice, this._dice()));
    const chip = (ic, leer, abajo) => { const t = el('span'); const c = el('div', 'chip', icono(ic), el('span', '', t, el('small', '', abajo))); this._pinta.push(() => { const x = leer(); ver(c, x); if (x) poner(t, x); }); return c; };
    const portada = el('div', 'tarjeta portada ancho', el('i'), el('i'), el('div', '', fecha, saludo, resto, el('p', 'dice', icono('creation'), dice)), el('div', 'chips',
      chip('home-account', () => { const x = [[YO, 'Tú'], ['person.mami', 'Mami']].filter(([i]) => this._e(i)?.state === 'home').map((p) => p[1]); return x.join(' y ') || 'Nadie'; }, 'En casa'),
      chip('server', () => { const m = this._maquinas(); return `${m.filter((x) => x.on || x.muda).length} de ${m.length}`; }, 'Máquinas'),
      chip('cctv', () => { const e = this._vigila(); return e && (e.state === 'on' ? 'Vigilando' : 'En pausa'); }, 'Cámara')));
    const modos = el('div', 'modos', this._accion('scene.dormir', 'Dormir', 'turn_on', 'weather-night', 'modo'), this._accion('scene.encender', 'Encender', 'turn_on', 'lightbulb-group', 'modo'));
    for (const [re, n, ic] of [[/_llegue$/, 'Llegué', 'home-import-outline'], [/_me_voy$/, 'Me voy', 'walk'], [/_wake_up_routine$/, 'Despertar', 'weather-sunset-up']]) { const id = Object.keys(this._hass?.states || {}).find((k) => k.startsWith('button.') && re.test(k)); if (id) modos.append(this._accion(id, n, 'press', ic, 'modo')); }
    const cosas = this._luces(); const cuenta = el('small'); this._pinta.push(() => { const x = cosas.filter((a) => !a.fijo && vivo(this._e(a.id))); poner(cuenta, x.length ? `${x.filter((a) => this._e(a.id).state === 'on').length} de ${x.length} encendidos` : 'Sin conexión con ellos'); });
    this._cajaAgenda = el('div');
    const maq = (id, nombre, ic) => this._fila(nombre, () => { const m = this._maquinas().find((x) => x.id === id); return { dato: m.on || m.muda ? 'Encendida' : 'Apagada', luz: m.on || m.muda ? 'si' : 'no' }; }, () => this._hojaMaquina(id), ic);
    v.append(el('div', 'reja', portada, el('div', 'pila par', this._tarjetaClima(), el('div', 'tarjeta crecer', this._cab('Modos'), modos)),
      el('div', 'tarjeta ancho lleno', this._cab('Aparatos', cuenta), el('div', 'aparatos', ...cosas.map((a) => this._aparato(a)))), el('div', 'tarjeta', this._cab('Agenda'), this._cajaAgenda),
      el('div', 'tarjeta', this._cab('Tu PC', (() => { const b = el('button', 'accion', 'Ver todo'); b.onclick = () => this._hojaMaquina('pc'); return b; })()), ...this._tablero()),
      el('div', 'tarjeta', this._cab('Cámara'), ...this._tarjetaCamara()),
      el('div', 'tarjeta', this._aviso(), maq('datacenter', 'Datacenter', 'server'), maq('casa', 'Casa', 'server-network'), maq('karen', 'Karen', 'creation'), maq('pc', 'Tu PC', 'desktop-tower-monitor'))));
  }

  // ---- Sala ----
  _v_sala(v) {
    // blink_liveview_proxy escucha este aviso y abre su ventana en directo.
    const directo = el('button', 'accion fuerte', icono('play'), 'Ver en directo'); directo.onclick = () => this.dispatchEvent(new CustomEvent('ll-custom', { detail: { blink_liveview_proxy: { slug: 'living_room', entity_id: 'camera.blink_live_living_room', title: 'Sala' } }, bubbles: true, composed: true, cancelable: true }));
    this._pinta.push(() => ver(directo, vivo(this._e(CAMARA))));
    const media = el('div'); let firma;
    this._pinta.push(() => { const m = Object.values(this._hass.states).filter((e) => e.entity_id.startsWith('media_player.') && vivo(e)); const f = m.map((e) => e.entity_id + e.state + (e.attributes.media_title || '')).join(); if (f === firma) return; firma = f;
      media.replaceChildren(...(m.length ? m.map((e) => { const b = el('button', 'fila', icono(e.state === 'playing' ? 'pause' : 'play'), el('span', 'crece', e.attributes.friendly_name || e.entity_id, e.attributes.media_title ? el('small', '', e.attributes.media_title) : null)); b.onclick = () => this._llamar(e.entity_id, 'media_play_pause').catch(() => {}); return b; }) : [el('p', 'nota', 'La tele y el Echo no están conectados.')])); });
    v.append(el('div', 'reja dos', el('div', 'tarjeta ancho', this._tit('cctv', 'Cámara', 'Sala'), ...this._tarjetaCamara(), el('div', 'acciones', directo, this._accion('button.blink_proxy_living_room_refresh_snapshot', 'Actualizar imagen', 'press', 'refresh'))),
      el('div', 'pila', el('div', 'tarjeta', this._cab('Vigilancia'), el('div', 'medidas', this._medida('Movimiento', () => { const e = this._vigila(); return e && { valor: e.state === 'on' ? 'Activo' : 'En pausa', pie: e.state === 'on' ? 'Te avisa' : 'Sin avisos', g: e.state === 'on' ? 'verde' : '' }; }, 'motion-sensor'),
        this._medida('Batería', () => { const e = this._e('binary_sensor.living_room_bateria'); return vivo(e) && { valor: e.state === 'on' ? 'Baja' : 'Bien', pie: e.state === 'on' ? 'Cámbiale las pilas' : 'Cámara', g: e.state === 'on' ? 'coral' : 'verde' }; }, 'battery'))),
      el('div', 'tarjeta', this._cab('Música y tele'), media))));
  }

  // ---- Balcón ----
  _v_balcon(v) {
    const sub = el('small'); const conecta = el('button', 'accion fuerte', 'Conectar lavadora'); conecta.onclick = () => this._navegar('/_my_redirect/config_flow_start?domain=midea'); const caja = el('div', 'acciones', conecta);
    this._pinta.push(() => { const l = this._lavadora(); ver(caja, !l); poner(sub, !l ? 'Falta iniciar sesión con la cuenta de su app.' : l.texto === 'Sin conexión' ? 'Apagada. Enciéndela para ver sus datos.' : l.min ? `${l.texto}. Termina a las ${hora(l.fin)}.` : l.texto); });
    const de = (n, clave, como, g, ic) => this._medida(n, () => { const l = this._lavadora(); const e = clave === 'temp' ? this._e(l?.ids.find((x) => x.entity_id.endsWith('_temperatura'))?.entity_id) : l?.de(clave); return vivo(e) && { valor: como(e), g }; }, ic);
    const nombreDe = (e) => (e.state === 'love' ? 'Love' : this._hass.formatEntityState?.(e) || e.state); const entero = (u) => (e) => `${Math.round(Number(e.state))} ${u}`;
    v.append(el('div', 'reja dos', el('div', 'tarjeta ancho', this._tit('washing-machine', 'Lavadora', 'Balcón', sub), el('div', 'medidas cuatro',
      this._medida('Le quedan', () => { const l = this._lavadora(); return l?.min && { valor: `${l.min} min`, pie: l.texto, g: 'turquesa' }; }, 'timer-sand'), de('Programa', 'wash_program', nombreDe, 'violeta', 'tune'), de('Temperatura', 'temp', entero('°C'), 'coral', 'thermometer'), de('Centrifugado', 'dehydration_speed', entero('rpm'), 'azul', 'rotate-right'), de('Nivel del agua', 'water_level', nombreDe, 'turquesa', 'waves')), caja)));
  }

  _pilas() {
    const lista = [['iPhone', 'cellphone', /^sensor\.iphone_de_[a-z]+_bateria_actual$/, /^sensor\.iphone_de_[a-z]+_battery_level_2$/], ['Apple Watch', 'watch', 'sensor.apple_watch_bateria', /^sensor\.iphone_de_[a-z]+1_watch_battery_level$/], ['iPad', 'tablet', /^sensor\.ipad_de_[a-z]+_bateria_actual$/, /^sensor\.ipad_de_[a-z]+_battery_level$/], ['iPad 6.ª gen.', 'tablet', 'sensor.ipad_sexta_generacion_bateria'], ['Teléfono de Mami', 'cellphone', 'sensor.mami_bateria_actual', 'sensor.25028rn03l_battery_level']];
    const c = el('div'); let firma;
    this._pinta.push(() => { const x = lista.map(([n, , ...ids]) => { const e = ids.map((i) => this._e(i)).find(vivo); return [n, parseFloat(e?.state), /última lectura/.test(e?.state || '')]; }).filter((y) => !Number.isNaN(y[1])); const f = JSON.stringify(x); if (f === firma) return; firma = f;
      c.replaceChildren(...(x.length ? x.map(([n, p, vieja]) => { const t = this._tira(n, p, p > 40 ? 'var(--bien)' : 'var(--sol)', null, 101); t.classList.toggle('mal', p <= 20); return t; }) : [el('p', 'nota', 'Ningún equipo ha enviado su batería.')])); });
    return c;
  }

  async _cargarAgenda() {
    if (!this._hass) return; const ini = new Date(); const fin = new Date(+ini + 7 * 864e5);
    const ids = Object.keys(this._hass.states).filter((k) => k.startsWith('calendar.') && !k.includes('epic_games') && vivo(this._e(k)));
    const limpio = (e) => ({ t: (e.summary || '').replace(/[\p{Extended_Pictographic}\u200d\ufe0f]/gu, '').trim() || 'Sin título', d: new Date(e.start.dateTime || `${e.start.date}T00:00:00`), todo: !e.start.dateTime });
    // Cada calendario se enseña en cuanto llega; el más lento no frena a los demás.
    const junta = []; let bien = 0;
    const muestra = () => { this._agenda = [...junta].sort((a, b) => a.d - b.d); this._agendaMal = !bien; this._pintarAgenda(); this._pintar(); };
    await Promise.allSettled(ids.map(async (id) => { junta.push(...(await this._hass.callApi('GET', `calendars/${id}?start=${ini.toISOString()}&end=${fin.toISOString()}`)).map(limpio)); bien += 1; if (junta.length && !this._agenda?.length) muestra(); }));
    muestra();
  }

  _pintarAgenda() {
    if (!this._cajaAgenda) return; const vacio = (t) => this._cajaAgenda.replaceChildren(el('p', 'nota', t));
    if (!this._agenda) { vacio('Leyendo tus calendarios…'); return; } if (!this._agenda.length) { vacio(this._agendaMal ? 'Tus calendarios no están conectados ahora.' : 'Nada en los próximos siete días.'); return; }
    const hoy = dia(new Date()); const man = dia(Date.now() + 864e5); let ultimo;
    this._cajaAgenda.replaceChildren(...this._agenda.slice(0, 5).map((e) => {
      const n = dia(e.d) === hoy || e.d < new Date() ? 'Hoy' : dia(e.d) === man ? 'Mañana' : e.d.toLocaleDateString('es-DO', { weekday: 'short', day: 'numeric' }); const rep = n === ultimo; ultimo = n;
      return el('div', 'fila', el('span', 'crece', rep ? null : el('small', 'cuando', n), e.t), el('span', 'dato', e.todo ? 'Todo el día' : hora(e.d))); }));
  }

  // El mapa es el de Home Assistant: enseña a la familia y los sitios guardados como zonas.
  async _mapa(caja) {
    const zonas = Object.keys(this._hass?.states || {}).filter((k) => k.startsWith('zone.')); const ayuda = await window.loadCardHelpers?.(); if (!ayuda) return;
    const m = ayuda.createCardElement({ type: 'map', entities: [this._id(YO), 'person.mami', ...zonas], theme_mode: 'dark', default_zoom: 15 });
    m.hass = this._hass; caja.replaceChildren(m); this._pinta.push(() => { m.hass = this._hass; });
  }

  // ---- Familia ----
  _v_familia(v) {
    const lugar = (s) => (s === 'home' ? 'En casa' : s === 'not_home' ? 'Fuera' : s);
    // Tras reiniciar Home Assistant todas las marcas son la del arranque: no se muestran.
    const gente = (n, id) => this._fila(n, () => { const e = this._e(id); if (!vivo(e)) return null; const d = new Date(e.last_changed); const arranque = new Date(this._e('zone.home')?.last_changed || 0);
      return { luz: e.state === 'home' ? 'si' : 'no', dato: lugar(e.state), sub: d - arranque < 180000 ? '' : `Desde ${dia(d) === dia(new Date()) ? '' : `el ${d.toLocaleDateString('es-DO', { day: 'numeric', month: 'long' })}, `}${hora(d)}` }; }, () => this._detalle(id), 'account');
    const mapa = el('button', 'accion', icono('arrow-expand'), 'Abrir en grande'); mapa.onclick = () => this._navegar('/map');
    const caja = el('div', 'mapa'); this._mapa(caja).catch(() => {});
    v.append(el('div', 'reja dos', el('div', 'tarjeta ancho', this._tit('map-marker', 'Mapa', 'Familia y sitios'), caja, el('div', 'acciones', mapa)),
      el('div', 'pila', el('div', 'tarjeta', this._cab('Dónde están'), gente('Tú', YO), gente('Mami', 'person.mami')), el('div', 'tarjeta', this._cab('Baterías', el('small', '', 'Última lectura')), this._pilas()))));
  }

  // ---- Sistema ----
  // Las cuatro máquinas con la misma forma: uso, espacio, discos y servicios (lunas).
  _maquinas() {
    const m = this._e('sensor.homelab_metricas')?.attributes || {}; const k = this._e('sensor.salud_karen')?.attributes || {}; const p = this._e('sensor.salud_pc')?.attributes || {};
    const seg = Date.now() / 1000; const fresco = seg - Date.parse(this._e('sensor.homelab_metricas')?.state) / 1000 < 400;
    const bonito = (n) => { const x = n.replace(/^karen-hindsight-/, 'memoria-').replace(/-1$/, '').replace(/[-_]+/g, ' ').trim(); return ({ docker: 'Docker', 'unifi os server': 'UniFi', adguard: 'AdGuard', opnsense: 'OPNsense', homeassistant: 'Home Assistant', qbittorrent: 'qBittorrent' })[x] || x[0].toUpperCase() + x.slice(1); };
    const nodo = (id, clave, nombre) => { const n = m.nodes?.[clave]; const h = m.salud?.[clave] || {};
      return { id, nombre, on: fresco && !!n, cpu: n?.cpu, ram: n?.memory, ramGb: n?.memory_total_gb, temp: h.temp, horas: n?.uptime_hours, discos: h.discos || [],
        espacio: (m.storage || []).filter((x) => x.node === clave && x.used != null).map((x) => ({ nombre: x.name, uso: x.used, libre: x.free_gb })),
        lunas: (m.workloads || []).filter((w) => w.node === clave).map((w) => ({ nombre: bonito(w.name), activo: w.status === 'running' })),
        lunas2: clave === 'Datacenter' ? (m.docker || []).filter((d) => d.status === 'running').map((d) => ({ nombre: bonito(d.name), activo: true })) : [] }; };
    const u = k.uso || {}; const pcOn = seg - (p.at || 0) < 90;
    return [nodo('datacenter', 'Datacenter', 'Datacenter'), nodo('casa', 'home', 'Casa'),
      { id: 'karen', nombre: 'Karen', on: seg - (k.at || 0) < 180, cpu: u.cpu, ram: u.memory, ramGb: u.memory_total_gb, temp: k.temp, horas: u.uptime_hours, discos: k.discos || [], espacio: u.root != null ? [{ nombre: 'Sistema', uso: u.root }] : [],
        lunas: k.karen?.servicios || [], lunas2: [], modo: k.karen?.modo, boton: 'button.pc_principal' },
      { id: 'pc', nombre: 'Tu PC', on: pcOn, muda: !pcOn && fresco && !!m.pc?.encendida, cpu: p.cpu, ram: p.memoria, temp: p.grafica?.temp, gpu: p.grafica, horas: p.horas, discos: [], espacio: (p.discos || []).map((d) => ({ nombre: d.nombre, uso: d.uso, libre: d.libre_gb })),
        lunas: (p.discos || []).map((d) => ({ nombre: d.nombre, activo: true })), lunas2: [], boton: 'button.encender_pc' }];
  }

  _avisos(ms) {
    const a = [];
    for (const m of ms) { const de = m.id === 'pc' ? 'de tu PC' : m.id === 'karen' ? 'de Karen' : `de ${m.nombre}`;
      if (!m.on) { if (m.id !== 'pc') a.push(`${m.nombre} no da señales.`); continue; }
      for (const d of m.espacio) if (d.uso >= 90) a.push(`${/^Disco/.test(d.nombre) ? `El ${d.nombre.replace('Disco', 'disco')}` : `El espacio ${d.nombre}`} ${de} está al ${Math.round(d.uso)} %.`);
      for (const d of m.discos) if (d.bien === false) a.push(`Un disco ${de} avisa de fallo.`);
      if (m.temp >= 82) a.push(`${m.nombre} está muy caliente.`);
      if (m.id === 'karen') for (const x of m.lunas) if (!x.activo) a.push(`${x.nombre} ${de} está parado.`); }
    return a;
  }

  _medidasDe(leer) {
    const m = (f) => () => { const x = leer(); return x?.on && f(x); };
    const uso = (k) => (x) => x[k] != null && { valor: `${Math.round(x[k])} %`, nivel: x[k] };
    return [this._medida('Procesador', m((x) => ({ ...uso('cpu')(x), pie: 'Ahora mismo', g: 'coral' }))), this._medida('Memoria', m((x) => ({ ...uso('ram')(x), pie: x.ramGb ? `de ${Math.round(x.ramGb)} GB` : 'En uso', g: 'verde' }))),
      this._medida('Gráfica', m((x) => x.gpu && { valor: `${x.gpu.uso} %`, nivel: x.gpu.uso, pie: `${x.gpu.nombre}, ${x.gpu.temp}°`, g: 'violeta' })), this._medida('Temperatura', m((x) => !x.gpu && x.temp != null && { valor: `${x.temp}°`, nivel: x.temp, pie: x.temp >= 80 ? 'Caliente' : 'Normal', g: 'turquesa' })),
      this._medida('Disco', m((x) => { const d = [...x.espacio].sort((a, b) => b.uso - a.uso)[0]; return d && { valor: `${Math.round(d.uso)} %`, nivel: d.uso, pie: d.libre != null ? `${d.nombre}, ${Math.round(d.libre)} GB libres` : d.nombre, g: d.uso >= 90 ? 'rosa' : 'azul' }; }))];
  }

  _encender(id) {
    const t = el('span'); const b = el('button', 'accion', icono('power'), t); let desde = 0; const mia = () => this._maquinas().find((m) => m.id === id);
    b.onclick = async () => { const m = mia(); if (!m?.boton) return; desde = Date.now(); this._pintar(); try { await this._llamar(m.boton, 'press'); } catch (_) { desde = 0; poner(t, 'No respondió'); } };
    this._pinta.push(() => { const m = mia(); ver(b, m?.boton); if (!m?.boton) return; const on = m.on || m.muda; if (on) desde = 0; const va = Date.now() - desde < 180000; b.disabled = on || va; b.classList.toggle('fuerte', !on && !va); poner(t, on ? 'Encendida' : va ? 'Encendiendo…' : id === 'pc' ? 'Encender mi PC' : 'Encender servidor'); });
    return b;
  }

  _hojaMaquina(id) {
    const lee = () => this._maquinas().find((m) => m.id === id); const m = lee(); const cuerpo = el('div'); let firma;
    const estado = (d) => `${d.bien === false ? 'Con fallos' : d.bien ? 'Sano' : 'En reposo'}${d.temp ? `, ${d.temp} °C` : ''}`;
    this._hoja(DIBUJOS[id], m.nombre, m.on ? `Encendida hace ${tiempo(m.horas)}` : m.muda ? 'Encendida, sin datos' : 'Sin señal', () => {
      this._pinta.push(() => { const x = lee(); const f = JSON.stringify([x.espacio, x.lunas, x.lunas2, x.discos, x.on, x.modo]); if (f === firma) return; firma = f; const g = [];
        if (!x.on) { cuerpo.replaceChildren(el('p', 'nota', 'No recibo datos de esta máquina ahora.')); return; }
        if (x.modo) g.push(el('p', 'sub', 'Karen piensa con'), el('p', '', x.modo === 'gpu' ? 'La gráfica de tu PC' : 'Su propio servidor'));
        if (x.espacio.length) g.push(el('p', 'sub', 'Espacio'), ...x.espacio.map((d) => this._tira(d.nombre, d.uso, 'var(--cian)', d.libre != null ? `${Math.round(d.libre)} GB libres` : '')));
        if (x.discos.length) g.push(el('p', 'sub', 'Salud de los discos'), ...x.discos.map((d) => el('div', 'fila', el('span', 'crece', d.nombre), el('span', `dato${d.bien === false ? ' mal' : ''}`, estado(d)))));
        const s = id === 'pc' ? [] : [...x.lunas, ...x.lunas2]; if (s.length) g.push(el('p', 'sub', id === 'karen' ? 'Partes de Karen' : 'Qué corre aquí'), el('div', 'fichas', ...s.map((y) => el('span', `ficha${y.activo ? '' : ' no'}`, el('i'), y.nombre))));
        cuerpo.replaceChildren(...g); });
      return [el('div', 'medidas', ...this._medidasDe(lee)), cuerpo, el('div', 'acciones', this._encender(id))]; });
  }

  _v_sistema(v) {
    const sub = el('small'); const mayor = (k, n) => () => { const x = this._maquinas().filter((m) => m.on && m[k] != null).sort((a, b) => b[k] - a[k])[0]; return x && { valor: `${Math.round(x[k])} %`, nivel: x[k], pie: x.nombre, g: n }; };
    const serv = () => this._maquinas().reduce((t, m) => t + (m.on && m.id !== 'pc' ? m.lunas.filter((x) => x.activo).length + m.lunas2.length : 0), 0);
    this._pinta.push(() => poner(sub, `${this._maquinas().filter((m) => m.on || m.muda).length} máquinas encendidas`));
    const lista = ['datacenter', 'casa', 'karen', 'pc'].map((id) => { const luz = el('i', 'luzita'); const s = el('small'); const tiras = el('div'); let firma; const nombre = el('strong');
      const b = el('button', 'maquina', el('div', 'quien', el('span', 'ico', icono(DIBUJOS[id])), el('span', 'crece', nombre, s), luz), tiras); b.onclick = () => this._hojaMaquina(id);
      this._pinta.push(() => { const m = this._maquinas().find((x) => x.id === id); const on = m.on || m.muda; const d = [...m.espacio].sort((a, z) => z.uso - a.uso)[0]; poner(nombre, m.nombre); luz.className = `luzita ${on ? (d?.uso >= 90 ? 'ojo' : '') : 'no'}`; poner(s, m.on ? `Hace ${tiempo(m.horas)}${m.ramGb ? `, ${Math.round(m.ramGb)} GB de memoria` : ''}${m.temp != null ? `, ${m.temp}°` : ''}` : m.muda ? 'Encendida, sin datos' : 'Apagada o sin señal');
        const f = JSON.stringify([m.on, m.cpu, m.ram, d, m.gpu]); if (f === firma) return; firma = f; tiras.replaceChildren(...(m.on ? [this._tira('Procesador', m.cpu, 'var(--ac)'), this._tira('Memoria', m.ram, 'var(--bien)'), ...(m.gpu ? [this._tira('Gráfica', m.gpu.uso, 'var(--sol)', null, 101)] : []), ...(d ? [this._tira('Disco', d.uso, 'var(--cian)')] : [])] : [])); });
      return b; });
    const anterior = el('button', 'accion', 'Panel anterior'); anterior.onclick = () => this._navegar('/dashboard-casa/panorama');
    v.append(el('div', 'reja dos', el('div', 'tarjeta ancho', this._tit('server', 'Tus máquinas', 'Servidores y PC', sub), this._aviso(), el('div', 'medidas cuatro',
      this._medida('Procesador', mayor('cpu', 'coral')), this._medida('Memoria', mayor('ram', 'verde')), this._medida('Disco más lleno', () => { const x = this._maquinas().filter((m) => m.on).flatMap((m) => m.espacio.map((d) => ({ ...d, de: m.nombre }))).sort((a, b) => b.uso - a.uso)[0]; return x && { valor: `${Math.round(x.uso)} %`, nivel: x.uso, pie: `${x.nombre}, ${x.de}`, g: x.uso >= 90 ? 'rosa' : 'azul' }; }),
      this._medida('Servicios', () => ({ valor: String(serv()), pie: 'En marcha', g: 'turquesa' }), 'check-decagram-outline')), el('p', 'sub', 'Toca una para ver todo'), ...lista),
    el('div', 'pila', el('div', 'tarjeta', this._cab('Encender'), el('p', 'nota', 'Funciona desde cualquier sitio de la casa.'), el('div', 'acciones', this._encender('pc'), this._encender('karen'))),
      el('div', 'tarjeta', this._cab('Baterías', el('small', '', 'Última lectura')), this._pilas()),
      el('div', 'tarjeta', this._cab('Internet'), el('div', 'medidas', this._medida('Bajada', () => this._mbps('sensor.docsis_velocidad_de_descarga', 'azul'), 'arrow-down'), this._medida('Subida', () => this._mbps('sensor.docsis_velocidad_de_subida', 'violeta'), 'arrow-up')),
        this._fila('Conexión', () => { const e = this._e('binary_sensor.docsis_estado_wan'); return { dato: e?.state === 'on' ? 'Conectada' : e?.state === 'off' ? 'Sin internet' : 'Sin dato', luz: e?.state === 'on' ? 'si' : 'no', mal: e?.state === 'off' }; }, null, 'web'), el('div', 'acciones', anterior)))));
  }
  _mbps(id, g) { const e = this._e(id); const n = Number(e?.state); return vivo(e) && !Number.isNaN(n) && { valor: n >= 100 ? String(Math.round(n)) : n.toFixed(1), pie: 'Mbps', g }; }

  // ---- Karen ----
  _v_karen(v) {
    const caja = el('div', 'charla'); caja.setAttribute('aria-live', 'polite'); const inp = el('input'); inp.placeholder = 'Escríbele'; inp.setAttribute('aria-label', 'Mensaje para Karen'); inp.autocomplete = 'off'; inp.enterKeyHint = 'send';
    const f = el('form', 'escribe', inp, (() => { const b = el('button', 'enviar', icono('arrow-up')); b.setAttribute('aria-label', 'Enviar'); return b; })());
    const dibuja = () => { caja.replaceChildren(...(this._charla.length ? this._charla.map((m) => el('div', m.q, m.t)) : [el('div', 'guia', 'Pregúntale por tu día, tus notas o la casa.')])); if (this._charla.length) f.scrollIntoView({ block: 'end' }); };
    f.onsubmit = async (ev) => { ev.preventDefault(); const t = inp.value.trim(); if (!t || this._pensando) return; inp.value = ''; inp.blur(); this._pensando = true; const r = { q: '', t: 'Pensando…' }; this._charla.push({ q: 'yo', t }, r); dibuja();
      try { const x = await this._hass.callWS({ type: 'conversation/process', text: t, language: 'es', agent_id: 'conversation.karen', conversation_id: this._cid || null }); this._cid = x.conversation_id; const falla = x.response?.response_type === 'error'; r.q = falla ? 'mal' : ''; r.t = x.response?.speech?.plain?.speech || 'No recibí respuesta.'; } catch (_) { r.q = 'mal'; r.t = 'Karen no respondió. Prueba otra vez.'; }
      this._pensando = false; if (this._vista === 'karen') dibuja(); };
    v.append(el('div', 'reja dos', el('div', 'tarjeta ancho', this._tit('creation', 'Karen', 'Tu asistente', el('small', '', 'La misma conversación de WhatsApp')), caja, f), el('div', 'tarjeta', this._cab('Pregúntale'), el('div', 'pila', ...['¿Qué tengo hoy en la agenda?', '¿Está encendida la luz?', '¿Qué me falta por hacer?', 'Recomiéndame una canción'].map((t) => { const b = el('button', 'modo', icono('message-outline'), t); b.onclick = () => { inp.value = t; f.requestSubmit(); }; return b; }))))); dibuja();
  }
}
if (!customElements.get('casa-horizonte')) customElements.define('casa-horizonte', CasaHorizonte);
