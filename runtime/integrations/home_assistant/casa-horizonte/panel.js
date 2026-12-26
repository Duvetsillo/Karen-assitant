// Casa · Horizonte. Interfaz propia para Home Assistant, sin dependencias.
// Un paisaje que sigue al sol: el bosque de día, el lago de noche. Siempre oscuro y con color,
// para no cansar la vista. Lo encendido se ilumina en ámbar.
const LUZ = 'switch.luz_habitacion_interruptor_1';
const ABANICO = 'switch.smart_switch_6231';
const YO = /^person\.(?!mami$)/;
const NEVERA = 'switch.smart_switch_d557';
const CAMARA = 'camera.blink_proxy_living_room';
const MOVIMIENTO = 'switch.blink_proxy_living_room_motion_detection';
const CLIMA = 'weather.forecast_casa';
const VISTAS = [['casa', 'Casa'], ['sala', 'Sala'], ['balcon', 'Balcón'], ['familia', 'Familia'], ['sistema', 'Sistema'], ['karen', 'Karen']];
const INICIO = 5; // la línea va de 5 a. m. a 5 a. m.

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
const enLinea = (d) => { const x = new Date(d); return (((x.getHours() + x.getMinutes() / 60 - INICIO + 24) % 24) / 24) * 100; };

// Cuánta noche hay según la altura del sol, y el tinte cálido de cuando está bajo.
const noche = (alt) => Math.min(1, Math.max(0, (3 - alt) / 10));
const calido = (alt) => Math.max(0, 1 - Math.abs(alt - 3) / 16);
const icono = (n) => { const i = document.createElement('ha-icon'); i.setAttribute('icon', `mdi:${n}`); i.setAttribute('aria-hidden', 'true'); return i; };
const ICONOS = { casa: 'home-variant', sala: 'sofa', balcon: 'washing-machine', familia: 'map-marker', sistema: 'server', karen: 'creation' };

const CSS = `
:host{display:block;--f:#101D1D;--t:#F5F2E9;--s:#C6CFC8;--r:rgba(226,238,228,.13);--sol:#FFB938;--agua:#7ACBE3;--bien:#8FD6A0;--mal:#FFA48C;
 --v:rgba(14,28,29,.64);--v2:rgba(190,220,205,.13);--canto:rgba(214,236,222,.15);--sombra:0 16px 40px -20px rgba(0,0,0,.6);
 color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI Variable Display","Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:-.011em;color-scheme:dark}
*{box-sizing:border-box}
button{font:inherit;letter-spacing:inherit;color:inherit;background:none;border:0;padding:0;margin:0;text-align:left;cursor:pointer;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
button:focus-visible,input:focus-visible{outline:2px solid var(--t);outline-offset:4px;border-radius:6px}
.app{position:relative;overflow-x:clip;min-height:100vh;min-height:100dvh;background:var(--f)}
.cielo{position:sticky;top:0;height:100vh;height:100lvh;margin-bottom:-100vh;margin-bottom:-100lvh;overflow:hidden;pointer-events:none;background:var(--f)}
.cielo i{position:absolute;inset:0;background:url(/local/casa/dia.webp) 62% 50%/cover}
.cielo i+i{background-image:url(/local/casa/noche.webp);opacity:var(--noche,0);transition:opacity 2s}
.cielo::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(8,18,22,.56),rgba(8,20,21,.5) 45%,rgba(8,20,20,.7)),rgba(150,70,20,calc(var(--calido,0)*.2))}
section,nav,.escribe,.boton{background:var(--v);border:1px solid var(--canto);box-shadow:var(--sombra);-webkit-backdrop-filter:blur(22px) saturate(1.35);backdrop-filter:blur(22px) saturate(1.35)}
section{border-radius:28px;padding:20px 20px 22px;margin-top:16px}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){section,nav,.escribe,.boton{background:var(--f)}}
@media(prefers-reduced-transparency:reduce){section,nav,.escribe,.boton{background:var(--f)}}
.capa{position:relative;max-width:1120px;margin:0 auto;padding:env(safe-area-inset-top) 16px calc(112px + env(safe-area-inset-bottom))}
.barra,.frase,.dia,h1{margin-left:8px;margin-right:8px}
.barra{display:flex;align-items:center;justify-content:space-between;height:68px;font-size:16px;font-variant-numeric:tabular-nums}
.menu{width:44px;height:44px;margin-left:-11px;display:grid;place-items:center}
.menu i{display:block;width:20px;height:8px;border:solid var(--t);border-width:1.5px 0}
.temp{min-height:44px;color:var(--s)}
.frase,.dia,h1,.barra,.leyenda,.astro{text-shadow:0 1px 14px rgba(4,14,16,.55)}
.frase{margin-top:28px;margin-bottom:0;font-size:31px;line-height:1.2;font-weight:500;letter-spacing:-.028em;text-wrap:pretty;max-width:19em}
.frase span{color:#DDE3DB}
.dia{position:relative;height:148px;margin-top:20px;font-variant-numeric:tabular-nums}
.dia .eje,.dia .ido{position:absolute;top:74px;height:2px;border-radius:1px}
.dia .eje{left:calc(var(--p) + 19px);right:0;background:var(--t);opacity:.28}
.dia .ido{left:0;width:max(0px,calc(var(--p) - 19px));background:linear-gradient(90deg,rgba(255,185,56,.25),var(--sol))}
.dia .agua{position:absolute;top:72px;height:5px;background:var(--agua);border-radius:3px}
.dia .cita{position:absolute;top:62px;width:1.5px;height:12px;background:var(--t)}
.dia .sol{position:absolute;top:75px;left:var(--p);width:26px;height:26px;border-radius:50%;background:var(--sol);transform:translate(-50%,-50%)}
.dia .ahora{position:absolute;top:18px;left:clamp(0px,calc(var(--p) - 34px),calc(100% - 74px));font-size:26px;font-weight:500;letter-spacing:-.03em;white-space:nowrap}
.dia .marca{position:absolute;top:98px;transform:translateX(-50%);font-size:13px;line-height:1.45;text-align:center;color:var(--s);white-space:nowrap}
.dia .marca b{display:block;font-weight:500;font-size:15px;color:var(--t)}
.dia .marca.extra{display:none}
h1{margin-top:28px;margin-bottom:26px;font-size:40px;line-height:1.1;font-weight:500;letter-spacing:-.035em}
h2{margin:0 0 6px;font-size:18px;font-weight:600;letter-spacing:-.018em}
section *~h2{margin-top:30px}
.fila:last-child{border-bottom:0}
.fila{display:flex;align-items:center;gap:18px;width:100%;min-height:64px;padding:12px 0;border-bottom:1px solid var(--r);font-size:17px;line-height:1.35}
.fila .crece{flex:1;min-width:0;overflow-wrap:anywhere}
.fila small{display:block;font-size:14px;color:var(--s)}
.fila .dato{color:var(--s);font-variant-numeric:tabular-nums;text-align:right}
.fila .dato.mal{color:var(--mal)}
.fila .cuando{flex:none;width:76px;color:var(--s);font-size:15px}
.botones{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:10px}
.boton{display:flex;flex-direction:column;justify-content:space-between;min-height:124px;padding:16px;border-radius:24px;transition:background .3s,color .3s,border-color .3s,transform .25s}
.boton:active{transform:scale(.97)}
.boton ha-icon{--mdc-icon-size:28px;width:28px;height:28px;color:var(--s)}
.boton strong{display:block;font-size:18px;font-weight:600;letter-spacing:-.02em}
.boton small{display:block;font-size:14px;color:var(--s)}
:is(.boton[aria-pressed=true],.boton.viva){background:var(--sol);border-color:transparent;color:#1E1503;box-shadow:0 18px 44px -20px rgba(255,185,56,.75);-webkit-backdrop-filter:none;backdrop-filter:none}
:is(.boton[aria-pressed=true],.boton.viva) :is(ha-icon,small){color:#3E2C05}
.boton.gira[aria-pressed=true] ha-icon{animation:gira 2.6s linear infinite}
.boton.fijo:not(.viva) ha-icon{color:var(--bien)}.boton.fijo.mal ha-icon,.boton.fijo.mal small{color:var(--mal)}
.boton.espera ha-icon{animation:late .7s ease-in-out infinite alternate}
@keyframes late{to{transform:scale(.72)}}
.acciones{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
.accion{min-height:46px;padding:0 20px;border:1px solid var(--canto);background:var(--v2);border-radius:23px;font-size:15px;transition:background .2s,color .2s,border-color .2s}
.accion:active,.accion.hecho{background:var(--sol);border-color:var(--sol);color:#1E1503}
.nota{margin:22px 0 0;font-size:15px;line-height:1.5;color:var(--s);max-width:34em}
.cifras{display:grid;grid-template-columns:1fr 1fr;gap:28px;padding:10px 0 20px;border-bottom:1px solid var(--r)}
.cifras b,.grande{display:block;font-size:46px;line-height:1.1;font-weight:500;letter-spacing:-.045em;font-variant-numeric:tabular-nums}
.cifras small{font-size:14px;color:var(--s)}
.cifras svg{display:block;width:100%;height:34px;margin-top:12px;overflow:visible}
.cifras path{fill:none;stroke:var(--agua);stroke-width:1.8;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.avance{height:1.5px;background:var(--r);margin-top:9px}
.avance i{display:block;height:3px;transform:translateY(-1px);background:var(--agua);border-radius:2px;transition:width .6s}
.avance i.alto{background:var(--mal)}
.camara{display:block;position:relative;width:100%;aspect-ratio:16/9;border-radius:18px;overflow:hidden;background:var(--r);margin-top:12px}
.camara img{width:100%;height:100%;object-fit:cover;display:block}
.charla{display:flex;flex-direction:column;align-items:flex-start;gap:12px;max-width:660px;font-size:17.5px;line-height:1.45}
.charla div{white-space:pre-wrap;overflow-wrap:anywhere;max-width:88%;padding:12px 17px;border-radius:22px 22px 22px 7px;background:var(--v);border:1px solid var(--canto);-webkit-backdrop-filter:blur(22px);backdrop-filter:blur(22px)}
.charla .yo{align-self:flex-end;border-radius:22px 22px 7px 22px;background:var(--sol);border-color:transparent;color:#1E1503}
.charla .guia{background:none;border:0;padding:0 8px;color:var(--s);-webkit-backdrop-filter:none;backdrop-filter:none}
.charla .mal{color:var(--mal)}
.escribe{display:flex;align-items:center;gap:14px;max-width:660px;margin-top:20px;border-radius:30px;padding:0 20px}
.escribe{scroll-margin-bottom:104px}
.escribe:focus-within{border-color:var(--sol)}
.escribe input{flex:1;min-width:0;height:56px;border:0;border-radius:0;background:none;color:var(--t);font:inherit;font-size:20px;letter-spacing:inherit;padding:0;outline:0}
.escribe input::placeholder{color:var(--s);opacity:1}
.enviar{min-height:44px;font-size:16px;font-weight:600;color:var(--sol)}
nav{position:fixed;z-index:5;inset:auto 12px calc(12px + env(safe-area-inset-bottom));display:flex;justify-content:space-between;padding:0 6px;border-radius:29px}
nav button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;flex:1;min-width:0;height:62px;padding:0;font-size:12px;color:var(--s);transition:color .2s}
nav ha-icon{--mdc-icon-size:22px;width:22px;height:22px}
nav button[aria-current=page]{color:var(--sol);font-weight:600}
.astros{display:grid;grid-template-columns:1fr 1fr;gap:6px 4px;margin:26px 0 18px}
.astro{display:block;text-align:center;padding:8px 2px 14px;border-radius:28px;border:1px solid transparent;transition:background .25s,border-color .25s}
.astro[aria-pressed=true]{background:var(--v);border-color:var(--canto)}
.astro strong{display:block;font-size:19px;font-weight:500;letter-spacing:-.02em}.astro small{display:block;font-size:14px;color:var(--s)}
.orbe{position:relative;display:block;width:min(100%,210px);aspect-ratio:1;margin:0 auto 4px}
.orbe svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.orbe .orbita{animation:gira 150s linear infinite;will-change:transform}.orbe .orbita.dos-{animation-duration:220s;animation-direction:reverse}
@keyframes gira{to{transform:rotate(360deg)}}
.orbita circle{fill:none;stroke:var(--t);stroke-opacity:.2;stroke-width:1}.orbita .luna{fill:var(--bien);stroke:none}.orbita .luna.no{fill:none;stroke-opacity:.55;stroke-width:1.3}
.anillo circle{fill:none;stroke-width:6;stroke:var(--t);stroke-opacity:.14}.anillo .lleno{stroke:var(--sol);stroke-opacity:1;stroke-linecap:round;transform:rotate(-90deg);transform-origin:50% 50%;transition:stroke-dasharray .9s ease-out}.anillo .lleno.b{stroke:var(--agua)}.anillo .lleno.alto{stroke:var(--mal);stroke-opacity:1}
.centro{position:absolute;inset:27.5%;border-radius:50%;display:grid;place-content:center;background:var(--v2);border:1px solid var(--canto);font-size:clamp(20px,6vw,29px);line-height:1;font-weight:500;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.astro.off .orbe{opacity:.55}.astro.off .centro{font-size:14px;letter-spacing:0;font-weight:400}
.leyenda{display:flex;flex-wrap:wrap;justify-content:center;gap:4px 18px;margin:0 0 20px;font-size:14px;color:var(--s)}.leyenda i{display:inline-block;width:9px;height:9px;margin-right:7px;border-radius:50%;background:var(--sol)}.leyenda .r i{background:var(--agua)}.leyenda .v i{background:var(--bien)}
.fichas{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.ficha{display:inline-flex;align-items:center;gap:8px;min-height:34px;padding:0 13px 0 11px;border-radius:17px;background:var(--v2);font-size:14.5px}
.ficha i{width:8px;height:8px;border-radius:50%;background:var(--bien)}.ficha.no{color:var(--s);background:none}.ficha.no i{background:none;border:1.5px solid var(--s)}
.fichas+h2{margin-top:22px}
.accion.encender{background:var(--sol);border-color:var(--sol);color:#0F171B;font-weight:600}.accion:disabled{opacity:.75;cursor:default}
.mapa{display:block;height:340px;border-radius:18px;overflow:hidden;margin-top:12px;isolation:isolate}.mapa>*{display:block;height:100%}
@media(min-width:760px){
 .astros{grid-template-columns:repeat(4,1fr);gap:12px;margin-top:34px}.centro{font-size:34px}.astro strong{font-size:22px}.mapa{height:460px}
 .capa{padding-left:40px;padding-right:40px;padding-bottom:64px}
 nav{position:absolute;inset:calc(10px + env(safe-area-inset-top)) 0 auto;gap:2px;height:48px;width:max-content;margin:0 auto;padding:0 8px;border-radius:24px}
 nav button{flex:none;flex-direction:row;gap:7px;height:46px;padding:0 12px;font-size:15px}nav ha-icon{--mdc-icon-size:19px;width:19px;height:19px}
 .botones{grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px;margin:10px 0 24px}.boton{min-height:148px;padding:20px}.boton strong{font-size:20px}
 section{padding:26px 28px 28px;margin-top:0}
 .frase{font-size:44px;line-height:1.14;margin-top:44px}.dia{height:172px;margin-top:36px}
 .dia .ahora{font-size:34px;top:8px;left:clamp(0px,calc(var(--p) - 42px),calc(100% - 92px))}.dia .marca.extra{display:block}
 .dos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start}h1{font-size:56px;margin-top:44px;margin-bottom:34px}.cifras b,.grande{font-size:60px}
}
@media(prefers-reduced-motion:reduce){*,*::after{animation:none!important;transition:none!important}}
`;

class CasaHorizonte extends HTMLElement {
  setConfig(config) { this._config = config; }
  getCardSize() { return 12; }

  connectedCallback() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: 'open' });
      this._charla = []; this._baja = []; this._sube = []; this._horas = []; this._agenda = null;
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
    this._bajaClima = this._hass.connection.subscribeMessage((m) => { this._horas = m.forecast || []; this._pintarDia(); this._pintar(); },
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
    const menu = el('button', 'menu', el('i')); menu.setAttribute('aria-label', 'Abrir el menú de Home Assistant');
    menu.onclick = () => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true }));
    this._temp = el('button', 'temp'); this._temp.setAttribute('aria-label', 'Ver el tiempo'); this._temp.onclick = () => this._detalle(CLIMA);
    this._cuerpo = el('main'); this._nav = el('nav'); this._nav.setAttribute('aria-label', 'Secciones');
    for (const [id, nombre] of VISTAS) { const b = el('button', '', icono(ICONOS[id]), nombre); b.dataset.id = id; b.onclick = () => this._ir(id); this._nav.append(b); }
    this.shadowRoot.append(st, el('div', 'app', el('div', 'cielo', el('i'), el('i')), el('div', 'capa', el('div', 'barra', menu, this._temp), this._cuerpo), this._nav));
    this._ir(location.hash.slice(1), true);
  }

  _ir(id, sinHistoria) {
    if (!VISTAS.some((v) => v[0] === id)) id = 'casa';
    if (!sinHistoria) history.replaceState(history.state, '', `#${id}`);
    this._vista = id; this._pinta = []; this._dia = null; this._cajaAgenda = null;
    for (const b of this._nav.children) { if (b.dataset.id === id) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); }
    const v = el('div', 'vista'); this[`_v_${id}`](v); this._cuerpo.replaceChildren(v);
    window.scrollTo(0, 0); this._pintarDia(); this._pintarAgenda(); this._pintar();
  }

  _pintar() {
    if (!this._hass || !this._pinta) return;
    const sol = this._e('sun.sun'); if (sol) this._pintarCielo(sol.attributes);
    const c = this._e(CLIMA); if (vivo(c)) poner(this._temp, `${Math.round(c.attributes.temperature)}°`);
    for (const f of this._pinta) { try { f(); } catch (e) { console.warn('casa-horizonte', e); } }
  }

  _pintarCielo({ elevation: alt = 30 }) {
    this.style.setProperty('--noche', noche(alt).toFixed(2)); this.style.setProperty('--calido', calido(alt).toFixed(2));
  }

  // ---- Piezas ----
  // Toda la ficha enciende o apaga; mantenerla pulsada abre los detalles.
  _cosa(id, nombre, sitio, fin, dibujo) {
    const st = el('small'); const b = el('button', `boton${dibujo === 'fan' ? ' gira' : ''}`, icono(dibujo), el('span', '', el('strong', '', nombre), st));
    let pulso; let largo = false; const soltar = () => clearTimeout(pulso);
    b.onpointerdown = () => { largo = false; pulso = setTimeout(() => { largo = true; this._detalle(id); }, 550); };
    b.onpointerup = soltar; b.onpointerleave = soltar; b.onpointercancel = soltar; b.oncontextmenu = (e) => e.preventDefault();
    b.onclick = async () => {
      if (largo || b._ocupado) return;
      const on = this._e(id)?.state === 'on'; b._ocupado = true; b.classList.add('espera'); poner(st, on ? 'Apagando…' : 'Encendiendo…');
      try { await this._llamar(id, on ? 'turn_off' : 'turn_on'); } catch (_) { poner(st, 'No respondió'); await new Promise((r) => setTimeout(r, 1800)); }
      b._ocupado = false; b.classList.remove('espera'); this._pintar();
    };
    this._pinta.push(() => { const e = this._e(id); ver(b, vivo(e)); if (!vivo(e) || b._ocupado) return;
      b.setAttribute('aria-pressed', String(e.state === 'on')); poner(st, `${sitio}, ${e.state === 'on' ? 'encendid' : 'apagad'}${fin}`); });
    return b;
  }

  _fila(nombre, leer, alTocar) {
    const sub = el('small'); const dato = el('span', 'dato'); const f = el(alTocar ? 'button' : 'div', 'fila', el('span', 'crece', nombre, sub), dato); if (alTocar) f.onclick = alTocar;
    this._pinta.push(() => { const r = leer(); ver(f, r); if (!r) return; poner(dato, r.dato || ''); poner(sub, r.sub || ''); ver(sub, r.sub); dato.classList.toggle('mal', !!r.mal); });
    return f;
  }

  _accion(id, nombre, servicio) {
    const b = el('button', 'accion', nombre);
    b.onclick = async () => { let t = 'Hecho'; try { await this._llamar(id, servicio); b.classList.add('hecho'); } catch (_) { t = 'No respondió'; } poner(b, t); setTimeout(() => { b.classList.remove('hecho'); poner(b, nombre); }, 1500); };
    this._pinta.push(() => { const e = this._e(id); ver(b, e && e.state !== 'unavailable'); });
    return b;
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

  _v_casa(v) {
    const saludo = el('span'); const resto = document.createTextNode(''); this._dia = el('div', 'dia'); this._dia.setAttribute('role', 'img'); this._cajaAgenda = el('div');
    this._pinta.push(() => { const [a, b] = this._frase(); poner(saludo, a); if (resto.data !== b) resto.data = b; this._moverSol(); });
    const nev = el('small'); const nevera = el('button', 'boton fijo', icono('fridge'), el('span', '', el('strong', '', 'Nevera'), nev)); nevera.onclick = () => this._detalle(NEVERA);
    this._pinta.push(() => { const e = this._e(NEVERA); nevera.classList.toggle('mal', e?.state !== 'on'); poner(nev, vivo(e) ? (e.state === 'on' ? 'Con corriente' : 'Sin corriente') : 'Sin conexión'); });
    const lavS = el('small'); const lav = el('button', 'boton fijo', icono('washing-machine'), el('span', '', el('strong', '', 'Lavadora'), lavS)); lav.onclick = () => this._ir('balcon');
    this._pinta.push(() => { const l = this._lavadora(); ver(lav, l); if (l) { poner(lavS, l.min ? `${l.texto}, ${l.min} min` : l.texto); lav.classList.toggle('viva', l.lavando); lav.classList.toggle('mal', l.mal); } });
    const acc = el('div', 'acciones', this._accion('scene.dormir', 'Dormir', 'turn_on'), this._accion('scene.encender', 'Encender', 'turn_on'));
    for (const [re, n] of [[/_llegue$/, 'Llegué'], [/_me_voy$/, 'Me voy'], [/_wake_up_routine$/, 'Despertar']]) { const id = Object.keys(this._hass?.states || {}).find((k) => k.startsWith('button.') && re.test(k)); if (id) acc.append(this._accion(id, n, 'press')); }
    const nota = el('p', 'nota'); this._pinta.push(() => { const f = [['switch.smart_switch_dd5a', 'el cargador'], ['switch.smart_switch_1a83', 'el air fryer']].filter(([id]) => !vivo(this._e(id))).map((x) => x[1]); ver(nota, f.length); poner(nota, `Sin conexión: ${f.join(' y ')}.`); });
    v.append(el('p', 'frase', saludo, resto), this._dia,
      el('div', 'botones', this._cosa(LUZ, 'Luz', 'Cuarto', 'a', 'lightbulb'), this._cosa(ABANICO, 'Abanico', 'Cuarto', 'o', 'fan'), this._cosa('switch.smart_switch_dd5a', 'Cargador', 'Escritorio', 'o', 'power-plug'), this._cosa('switch.smart_switch_1a83', 'Air fryer', 'Cocina', 'o', 'pot-steam'), lav, nevera), el('div', 'dos',
        el('section', '', el('h2', '', 'Agenda'), this._cajaAgenda), el('section', '', el('h2', '', 'Rutinas'), acc, nota)));
  }

  _moverSol() {
    if (!this._dia) return; const ahora = new Date(); this._dia.style.setProperty('--p', `${enLinea(ahora).toFixed(2)}%`);
    const t = hora(ahora).replace(/\s*[ap]\.?\s*m\.?/i, ''); if (this._reloj) poner(this._reloj, t); this._dia.setAttribute('aria-label', `Son las ${hora(ahora)}`);
  }

  _pintarDia() {
    if (!this._dia) return; const ahora = new Date(); const ini = new Date(ahora); if (ahora.getHours() < INICIO) ini.setDate(ini.getDate() - 1); ini.setHours(INICIO, 0, 0, 0); const fin = new Date(+ini + 864e5);
    const dentro = (d) => d >= ini && d < fin; const nodos = [el('div', 'eje'), el('div', 'ido')];
    for (const x of this._horas) { const d = new Date(x.datetime); if (dentro(d) && x.precipitation >= 0.1) { const s = el('div', 'agua'); s.style.cssText = `left:${enLinea(d)}%;width:${100 / 24}%`; nodos.push(s); } }
    for (const e of this._agenda || []) if (!e.todo && dentro(e.d)) { const c = el('div', 'cita'); c.style.left = `${enLinea(e.d)}%`; nodos.push(c); }
    for (const h of [6, 9, 12, 15, 18, 21, 0, 3]) { const d = new Date(ini); d.setHours(h); if (h < INICIO) d.setDate(d.getDate() + 1); const p = this._horas.find((x) => Math.abs(new Date(x.datetime) - d) < 1800000);
      const m = el('div', `marca${h % 6 ? ' extra' : ''}`, p ? el('b', '', `${Math.round(p.temperature)}°`) : null, h === 12 ? '12 m.' : hora(d, true)); m.style.left = `${enLinea(d)}%`; nodos.push(m); }
    this._reloj = el('div', 'ahora'); nodos.push(el('div', 'sol'), this._reloj); this._dia.replaceChildren(...nodos); this._moverSol();
  }

  async _cargarAgenda() {
    if (!this._hass) return; const ini = new Date(); const fin = new Date(+ini + 7 * 864e5);
    const ids = Object.keys(this._hass.states).filter((k) => k.startsWith('calendar.') && !k.includes('epic_games') && vivo(this._e(k)));
    const limpio = (e) => ({ t: (e.summary || '').replace(/[\p{Extended_Pictographic}\u200d\ufe0f]/gu, '').trim() || 'Sin título', d: new Date(e.start.dateTime || `${e.start.date}T00:00:00`), todo: !e.start.dateTime });
    // Cada calendario se enseña en cuanto llega; el más lento no frena a los demás.
    const junta = []; let bien = 0;
    const muestra = () => { this._agenda = [...junta].sort((a, b) => a.d - b.d); this._agendaMal = ids.length > 0 && !bien; this._pintarAgenda(); this._pintarDia(); this._pintar(); };
    await Promise.allSettled(ids.map(async (id) => { junta.push(...(await this._hass.callApi('GET', `calendars/${id}?start=${ini.toISOString()}&end=${fin.toISOString()}`)).map(limpio)); bien += 1; if (junta.length && !this._agenda?.length) muestra(); }));
    muestra();
  }

  _pintarAgenda() {
    if (!this._cajaAgenda) return; const vacio = (t) => this._cajaAgenda.replaceChildren(el('p', 'nota', t));
    if (!this._agenda) { vacio('Leyendo tus calendarios…'); return; } if (!this._agenda.length) { vacio(this._agendaMal ? 'No pude leer tus calendarios.' : 'Nada en los próximos siete días.'); return; }
    const hoy = dia(new Date()); const man = dia(Date.now() + 864e5); let ultimo;
    this._cajaAgenda.replaceChildren(...this._agenda.slice(0, 5).map((e) => {
      const n = dia(e.d) === hoy || e.d < new Date() ? 'Hoy' : dia(e.d) === man ? 'Mañana' : e.d.toLocaleDateString('es-DO', { weekday: 'short', day: 'numeric' }); const rep = n === ultimo; ultimo = n;
      return el('div', 'fila', el('span', 'cuando', rep ? '' : n), el('span', 'crece', e.t), el('span', 'dato', e.todo ? 'Todo el día' : hora(e.d))); }));
  }

  // ---- Sala ----
  _v_sala(v) {
    const img = el('img'); img.alt = 'Última imagen de la cámara de la sala'; const pie = el('p', 'nota'); pie.style.marginTop = '12px'; const cam = el('button', 'camara', img); cam.onclick = () => this._detalle(CAMARA);
    this._pinta.push(() => { const e = this._e(CAMARA); const u = e?.attributes.entity_picture; if (!vivo(e) || !u) { poner(pie, 'Cámara sin conexión'); return; }
      const k = String(e.attributes.snapshot_id || e.last_updated); if (img.dataset.k !== u + k) { img.dataset.k = u + k; img.src = `${u}${u.includes('?') ? '&' : '?'}t=${encodeURIComponent(k)}`; }
      const d = new Date(e.attributes.snapshot_taken || NaN); poner(pie, Number.isNaN(+d) ? 'Última imagen' : `${dia(d) === dia(new Date()) ? 'Hoy' : d.toLocaleDateString('es-DO', { day: 'numeric', month: 'long' })}, ${hora(d)}`); });
    // blink_liveview_proxy escucha este aviso y abre su ventana en directo.
    const directo = el('button', 'accion', 'Ver en directo');
    directo.onclick = () => this.dispatchEvent(new CustomEvent('ll-custom', { detail: { blink_liveview_proxy: { slug: 'living_room', entity_id: 'camera.blink_live_living_room', title: 'Sala' } }, bubbles: true, composed: true, cancelable: true }));
    const media = el('div'); let firma;
    this._pinta.push(() => { const m = Object.values(this._hass.states).filter((e) => e.entity_id.startsWith('media_player.') && vivo(e)); const f = m.map((e) => e.entity_id + e.state + (e.attributes.media_title || '')).join(); if (f === firma) return; firma = f;
      media.replaceChildren(...(m.length ? m.map((e) => { const b = el('button', 'fila', el('span', 'crece', e.attributes.friendly_name || e.entity_id, e.attributes.media_title ? el('small', '', e.attributes.media_title) : null), el('span', 'dato', e.state === 'playing' ? 'Pausar' : 'Reproducir')); b.onclick = () => this._llamar(e.entity_id, 'media_play_pause').catch(() => {}); return b; }) : [el('p', 'nota', 'La tele y el Echo no están conectados.')])); });
    v.append(el('h1', '', 'Sala'), el('div', 'dos', el('section', '', el('h2', '', 'Cámara'), cam, pie, el('div', 'acciones', directo, this._accion('button.blink_proxy_living_room_refresh_snapshot', 'Actualizar imagen', 'press'))),
      el('section', '', el('h2', '', 'Vigilancia'), this._fila('Aviso de movimiento', () => { const e = this._e(MOVIMIENTO); return vivo(e) && { dato: e.state === 'on' ? 'Activado' : 'Desactivado' }; }, () => this._detalle(MOVIMIENTO)),
        this._fila('Batería de la cámara', () => { const e = this._e('binary_sensor.living_room_bateria'); return vivo(e) && { dato: e.state === 'on' ? 'Baja' : 'Bien', mal: e.state === 'on' }; }), el('h2', '', 'Música y tele'), media)));
  }

  // ---- Balcón ----
  _v_balcon(v) {
    const gr = el('span', 'grande'); const sub = el('p', 'nota'); sub.style.marginTop = '6px'; const conecta = el('button', 'accion', 'Conectar lavadora'); conecta.onclick = () => this._navegar('/_my_redirect/config_flow_start?domain=midea'); const caja = el('div', 'acciones', conecta);
    this._pinta.push(() => { const l = this._lavadora(); ver(caja, !l); if (!l) { poner(gr, 'Lavadora'); poner(sub, 'Está en la red, pero falta iniciar sesión con la cuenta de su app.'); return; }
      poner(gr, l.min ? `${l.min} min` : l.texto); poner(sub, l.min ? `${l.texto}. Termina a las ${hora(l.fin)}.` : 'Lavadora'); });
    const ajuste = (nombre, clave, como) => this._fila(nombre, () => { const e = clave === 'temp' ? this._e(this._lavadora()?.ids.find((x) => x.entity_id.endsWith('_temperatura'))?.entity_id) : this._lavadora()?.de(clave); return vivo(e) && { dato: como(e) }; });
    const nombreDe = (e) => (e.state === 'love' ? 'Love' : this._hass.formatEntityState?.(e) || e.state); const entero = (u) => (e) => `${Math.round(Number(e.state))} ${u}`;
    v.append(el('h1', '', 'Balcón'), el('div', 'dos', el('section', '', el('h2', '', 'Lavadora'), gr, sub, caja), el('section', '', el('h2', '', 'Ajuste elegido'), ajuste('Programa', 'wash_program', nombreDe), ajuste('Temperatura', 'temp', entero('°C')), ajuste('Centrifugado', 'dehydration_speed', entero('rpm')), ajuste('Nivel del agua', 'water_level', nombreDe))));
  }

  _bat(n, ...ids) { return this._fila(n, () => { const e = ids.map((x) => this._e(x)).find(vivo); const p = parseFloat(e?.state); return vivo(e) && !Number.isNaN(p) && { dato: `${Math.round(p)} %`, sub: /última lectura/.test(e.state) ? 'Última lectura' : '', mal: p <= 20 }; }, () => this._detalle(ids.find((x) => vivo(this._e(x))) || ids[0])); }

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
      return { dato: lugar(e.state), sub: d - arranque < 180000 ? '' : `Desde ${dia(d) === dia(new Date()) ? '' : `el ${d.toLocaleDateString('es-DO', { day: 'numeric', month: 'long' })}, `}${hora(d)}` }; }, () => this._detalle(id));
    const mapa = el('button', 'accion', 'Abrir en grande'); mapa.onclick = () => this._navegar('/map');
    const caja = el('div', 'mapa'); this._mapa(caja).catch(() => {});
    v.append(el('h1', '', 'Familia'), el('div', 'dos', el('section', '', el('h2', '', 'Dónde están'), gente('Tú', YO), gente('Mami', 'person.mami'), this._bat('Batería de Mami', 'sensor.mami_bateria_actual', 'sensor.25028rn03l_battery_level')),
      el('section', '', el('h2', '', 'Mapa'), caja, el('div', 'acciones', mapa))));
  }

  // ---- Sistema ----
  _grafica(id, nombre, serie) {
    const b = el('b'); const ns = 'http://www.w3.org/2000/svg'; const svg = document.createElementNS(ns, 'svg'); svg.setAttribute('viewBox', '0 0 100 34'); svg.setAttribute('preserveAspectRatio', 'none'); svg.setAttribute('aria-hidden', 'true'); const p = document.createElementNS(ns, 'path'); svg.append(p); let ultimo;
    const caja = el('div', '', b, el('small', '', nombre), svg);
    this._pinta.push(() => { const e = this._e(id); const n = Number(e?.state); ver(caja, vivo(e)); if (!vivo(e) || Number.isNaN(n)) return; poner(b, n >= 100 ? String(Math.round(n)) : n.toFixed(1)); if (e.last_updated !== ultimo) { ultimo = e.last_updated; serie.push(n); if (serie.length > 60) serie.shift(); }
      const mx = Math.max(1, ...serie); p.setAttribute('d', serie.length > 1 ? serie.map((y, i) => `${i ? 'L' : 'M'}${((i / (serie.length - 1)) * 100).toFixed(1)} ${(33 - (y / mx) * 32).toFixed(1)}`).join('') : 'M0 33L100 33'); });
    return caja;
  }

  // Cada máquina es un cuerpo: anillos de procesador y memoria, y sus servicios girando como lunas.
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

  _astro(id, elegir) {
    const ns = 'http://www.w3.org/2000/svg'; const svg = (cls) => { const n = document.createElementNS(ns, 'svg'); n.setAttribute('viewBox', '0 0 200 200'); n.setAttribute('class', cls); n.setAttribute('aria-hidden', 'true'); return n; };
    const o1 = svg('orbita'); const o2 = svg('orbita dos-'); const an = svg('anillo');
    an.innerHTML = [[68, ''], [58, ' b']].map(([rd, c]) => `<circle cx="100" cy="100" r="${rd}"/><circle class="lleno${c}" cx="100" cy="100" r="${rd}" pathLength="100" stroke-dasharray="0 100"/>`).join('');
    const [cpu, ram] = an.querySelectorAll('.lleno'); const centro = el('span', 'centro'); const st = el('strong'); const sub = el('small'); let firma;
    const b = el('button', 'astro', el('span', 'orbe', o1, o2, an, centro), st, sub); b.onclick = () => elegir(id);
    const lunas = (n, xs, rd, g) => { n.innerHTML = xs.length ? `<circle cx="100" cy="100" r="${rd}"/>${xs.map((x, i) => { const t = (i / xs.length) * 2 * Math.PI; return `<circle class="luna${x.activo ? '' : ' no'}" cx="${(100 + rd * Math.cos(t)).toFixed(1)}" cy="${(100 + rd * Math.sin(t)).toFixed(1)}" r="${g}"/>`; }).join('')}` : ''; };
    b.pinta = (m, elegida) => {
      b.setAttribute('aria-pressed', String(elegida)); b.classList.toggle('off', !m.on); poner(st, m.nombre);
      const f = m.on ? JSON.stringify([m.lunas.map((x) => x.activo), m.lunas2.length]) : ''; if (f !== firma) { firma = f; lunas(o1, m.on ? m.lunas : [], 82, 4); lunas(o2, m.on ? m.lunas2 : [], 95, 2.4); }
      for (const [n, x] of [[cpu, m.cpu], [ram, m.ram]]) { const y = m.on ? Math.max(1, Math.min(100, x || 0)) : 0; n.setAttribute('stroke-dasharray', `${y} 100`); n.classList.toggle('alto', m.on && x >= 90); n.style.visibility = y ? '' : 'hidden'; }
      poner(centro, m.on ? (m.temp != null ? `${m.temp}°` : `${Math.round(m.cpu || 0)} %`) : m.muda ? 'Sin datos' : 'Apagada');
      const n = m.lunas.filter((x) => x.activo).length + m.lunas2.length; const t = !m.on ? (m.muda ? 'Encendida, sin sesión' : 'Sin señal') : m.id === 'pc' ? (m.gpu ? `${m.gpu.nombre}, ${m.gpu.uso} %` : 'Encendida') : `${n} servicios`; poner(sub, m.id === 'pc' && !m.on && !m.muda ? 'Toca para encenderla' : t);
      b.setAttribute('aria-label', `${m.nombre}, ${t}${m.on ? `, procesador ${Math.round(m.cpu)} %, memoria ${Math.round(m.ram)} %` : ''}`);
    };
    return b;
  }

  _encender() {
    const b = el('button', 'accion'); let desde = 0; let cual;
    b.onclick = async () => { const m = b.m; if (!m?.boton) return; desde = Date.now(); cual = m.id; try { await this._llamar(m.boton, 'press'); } catch (_) { desde = 0; poner(b, 'No respondió'); return; } b.pinta(m); };
    b.pinta = (m) => { b.m = m; ver(b, m.boton); if (!m.boton) return; const on = m.on || m.muda; if (on && cual === m.id) desde = 0; const va = cual === m.id && Date.now() - desde < 180000;
      b.disabled = on || va; b.classList.toggle('encender', !on); poner(b, on ? 'Ya está encendida' : va ? 'Encendiendo, dale un par de minutos…' : m.id === 'pc' ? 'Encender mi PC' : 'Encender servidor'); };
    return b;
  }

  _v_sistema(v) {
    this._astroSel ||= 'pc'; const orden = ['datacenter', 'casa', 'karen', 'pc']; const elegir = (id) => { this._astroSel = id; firma = null; this._pintar(); };
    const astros = orden.map((id) => this._astro(id, elegir)); const estado = document.createTextNode(''); const cuenta = el('span'); const ficha = el('div'); const corre = el('div'); const titulo = el('h2'); const prende = this._encender(); let firma;
    const tiempo = (h) => (h == null ? '—' : h < 1 ? `${Math.max(1, Math.round(h * 60))} min` : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} días`);
    const barra = (n, p, nota, tope = 90) => { const i = el('i', p >= tope ? 'alto' : ''); i.style.width = `${Math.min(100, p || 0)}%`; return el('div', 'fila', el('span', 'crece', n, nota ? el('small', '', nota) : null, el('div', 'avance', i)), el('span', `dato${p >= tope ? ' mal' : ''}`, `${Math.round(p || 0)} %`)); };
    const dato = (n, t) => el('div', 'fila', el('span', 'crece', n), el('span', 'dato', t)); const fichas = (xs) => el('div', 'fichas', ...xs.map((x) => el('span', `ficha${x.activo ? '' : ' no'}`, el('i'), x.nombre)));
    this._pinta.push(() => {
      const ms = this._maquinas(); const av = this._avisos(ms); const vivas = ms.filter((m) => m.on || m.muda).length; const serv = ms.reduce((t, m) => t + (m.on && m.id !== 'pc' ? m.lunas.filter((x) => x.activo).length + m.lunas2.length : 0), 0);
      poner(cuenta, `${vivas} máquinas encendidas, ${serv} servicios en marcha. `); const e = av.length ? av.slice(0, 2).join(' ') : 'Todo en orden.'; if (estado.data !== e) estado.data = e;
      ms.forEach((m, i) => astros[i].pinta(m, m.id === this._astroSel)); const m = ms.find((x) => x.id === this._astroSel); prende.pinta(m); const f = JSON.stringify(m); if (f === firma) return; firma = f;
      poner(titulo, m.nombre);
      if (!m.on) { ficha.replaceChildren(el('p', 'nota', m.muda ? 'Está encendida, pero aún no ha enviado sus datos.' : m.id === 'pc' ? 'Está apagada o suspendida.' : 'No recibo datos de esta máquina.')); corre.replaceChildren(el('p', 'nota', 'Nada que mostrar por ahora.')); return; }
      ficha.replaceChildren(barra('Procesador', m.cpu), barra('Memoria', m.ram, m.ramGb ? `de ${Math.round(m.ramGb)} GB` : ''), ...(m.gpu ? [barra('Gráfica', m.gpu.uso, `${m.gpu.nombre}, memoria al ${m.gpu.memoria} %`, 101)] : []),
        ...(m.temp != null ? [dato(m.gpu ? 'Temperatura de la gráfica' : 'Temperatura', `${m.temp} °C`)] : []), dato('Encendida hace', tiempo(m.horas)),
        ...(m.modo ? [dato('Karen piensa con', m.modo === 'gpu' ? 'la gráfica de tu PC' : 'su propio servidor')] : []));
      const g = [];
      if (m.id !== 'pc') g.push(el('h2', '', m.id === 'karen' ? 'Partes de Karen' : 'Qué corre aquí'), fichas([...m.lunas, ...m.lunas2]));
      if (m.espacio.length) g.push(el('h2', '', 'Espacio'), ...m.espacio.map((d) => barra(d.nombre, d.uso, d.libre != null ? `${Math.round(d.libre)} GB libres` : '')));
      if (m.discos.length) g.push(el('h2', '', 'Salud de los discos'), ...m.discos.map((d) => { const x = dato(d.nombre, `${d.bien === false ? 'Con fallos' : d.bien ? 'Sano' : 'En reposo'}${d.temp ? `, ${d.temp} °C` : ''}`); x.lastChild.classList.toggle('mal', d.bien === false); return x; }));
      corre.replaceChildren(...g);
    });
    const anterior = el('button', 'accion', 'Panel anterior'); anterior.onclick = () => this._navegar('/dashboard-casa/panorama');
    const cifras = el('div', 'cifras', this._grafica('sensor.docsis_velocidad_de_descarga', 'Mbps de bajada', this._baja), this._grafica('sensor.docsis_velocidad_de_subida', 'Mbps de subida', this._sube)); this._pinta.push(() => ver(cifras, vivo(this._e('sensor.docsis_velocidad_de_descarga'))));
    v.append(el('p', 'frase', cuenta, estado), el('div', 'astros', ...astros), el('div', 'leyenda', el('span', '', el('i'), 'Procesador'), el('span', 'r', el('i'), 'Memoria'), el('span', 'v', el('i'), 'Servicios')), el('div', 'dos',
      el('section', '', titulo, ficha, el('div', 'acciones', prende)), el('section', '', corre),
      el('section', '', el('h2', '', 'Tus equipos'), this._bat('iPhone', /^sensor\.iphone_de_[a-z]+_bateria_actual$/, /^sensor\.iphone_de_[a-z]+_battery_level_2$/), this._bat('Apple Watch', 'sensor.apple_watch_bateria', /^sensor\.iphone_de_[a-z]+1_watch_battery_level$/), this._bat('iPad', /^sensor\.ipad_de_[a-z]+_bateria_actual$/, /^sensor\.ipad_de_[a-z]+_battery_level$/), this._bat('iPad 6.ª generación', 'sensor.ipad_sexta_generacion_bateria')),
      el('section', '', el('h2', '', 'Internet'), cifras, this._fila('Conexión', () => { const e = this._e('binary_sensor.docsis_estado_wan'); return e && { dato: e.state === 'on' ? 'Conectada' : e.state === 'off' ? 'Sin internet' : 'El router no da el dato', mal: e.state === 'off' }; }), el('div', 'acciones', anterior))));
  }

  // ---- Karen ----
  _v_karen(v) {
    const caja = el('div', 'charla'); caja.setAttribute('aria-live', 'polite'); const inp = el('input'); inp.placeholder = 'Escríbele'; inp.setAttribute('aria-label', 'Mensaje para Karen'); inp.autocomplete = 'off'; inp.enterKeyHint = 'send';
    const f = el('form', 'escribe', inp, el('button', 'enviar', 'Enviar'));
    const dibuja = () => { caja.replaceChildren(...(this._charla.length ? this._charla.map((m) => el('div', m.q, m.t)) : [el('div', 'guia', 'Pregúntale por tu día, tus notas o la casa.')])); if (this._charla.length) f.scrollIntoView({ block: 'end' }); };
    f.onsubmit = async (ev) => { ev.preventDefault(); const t = inp.value.trim(); if (!t || this._pensando) return; inp.value = ''; this._pensando = true; const r = { q: '', t: 'Pensando…' }; this._charla.push({ q: 'yo', t }, r); dibuja();
      try { const x = await this._hass.callWS({ type: 'conversation/process', text: t, language: 'es', agent_id: 'conversation.karen', conversation_id: this._cid || null }); this._cid = x.conversation_id; const falla = x.response?.response_type === 'error'; r.q = falla ? 'mal' : ''; r.t = x.response?.speech?.plain?.speech || 'No recibí respuesta.'; } catch (_) { r.q = 'mal'; r.t = 'Karen no respondió. Prueba otra vez.'; }
      this._pensando = false; if (this._vista === 'karen') dibuja(); };
    v.append(el('h1', '', 'Karen'), caja, f); dibuja();
  }
}
if (!customElements.get('casa-horizonte')) customElements.define('casa-horizonte', CasaHorizonte);
