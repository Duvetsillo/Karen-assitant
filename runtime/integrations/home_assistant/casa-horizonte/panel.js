// Casa · Horizonte. Interfaz propia para Home Assistant, sin dependencias.
// Una idea: la línea del día. El sol marca la hora y cada cosa encendida es un sol pequeño.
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

const CSS = `
:host{display:block;--f:#ECEFF0;--t:#121617;--s:#596266;--r:rgba(18,22,23,.15);--sol:#FFB300;--agua:#2F7F9B;--mal:#A8321A;
 color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI Variable Display","Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:-.011em}
:host([noche]){--f:#0E1113;--t:#EDF0F0;--s:#98A2A6;--r:rgba(237,240,240,.17);--sol:#FFC23D;--agua:#74BCD4;--mal:#FF9D82}
*{box-sizing:border-box}
button{font:inherit;letter-spacing:inherit;color:inherit;background:none;border:0;padding:0;margin:0;text-align:left;cursor:pointer;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
button:focus-visible,input:focus-visible{outline:2px solid var(--t);outline-offset:4px;border-radius:6px}
.app{min-height:100vh;min-height:100dvh;background:var(--f)}
.capa{max-width:1120px;margin:0 auto;padding:env(safe-area-inset-top) 24px calc(104px + env(safe-area-inset-bottom))}
.barra{display:flex;align-items:center;justify-content:space-between;height:68px;font-size:16px;font-variant-numeric:tabular-nums}
.menu{width:44px;height:44px;margin-left:-11px;display:grid;place-items:center}
.menu i{display:block;width:20px;height:8px;border:solid var(--t);border-width:1.5px 0}
.temp{min-height:44px;color:var(--s)}
.frase{margin:28px 0 0;font-size:31px;line-height:1.2;font-weight:500;letter-spacing:-.028em;text-wrap:pretty;max-width:19em}
.frase span{color:var(--s)}
.dia{position:relative;height:148px;margin:20px 0 0;font-variant-numeric:tabular-nums}
.dia .eje,.dia .ido{position:absolute;top:74px;left:0;height:1.5px;background:var(--r);width:100%}
.dia .ido{background:var(--t);width:var(--p)}
.dia .agua{position:absolute;top:72px;height:5px;background:var(--agua);border-radius:3px}
.dia .cita{position:absolute;top:62px;width:1.5px;height:12px;background:var(--t)}
.dia .sol{position:absolute;top:75px;left:var(--p);width:26px;height:26px;border-radius:50%;background:var(--sol);transform:translate(-50%,-50%);box-shadow:0 0 0 6px var(--f)}
.dia .ahora{position:absolute;top:18px;left:clamp(0px,calc(var(--p) - 34px),calc(100% - 74px));font-size:26px;font-weight:500;letter-spacing:-.03em;white-space:nowrap}
.dia .marca{position:absolute;top:98px;transform:translateX(-50%);font-size:13px;line-height:1.45;text-align:center;color:var(--s);white-space:nowrap}
.dia .marca b{display:block;font-weight:500;font-size:15px;color:var(--t)}
.dia .marca.extra{display:none}
h1{margin:28px 0 0;font-size:40px;line-height:1.1;font-weight:500;letter-spacing:-.035em}
h2{margin:40px 0 4px;font-size:15px;font-weight:400;color:var(--s)}
.fila{display:flex;align-items:center;gap:18px;width:100%;min-height:64px;padding:12px 0;border-bottom:1px solid var(--r);font-size:17px;line-height:1.35}
.fila .crece{flex:1;min-width:0;overflow-wrap:anywhere}
.fila small{display:block;font-size:14px;color:var(--s)}
.fila .dato{color:var(--s);font-variant-numeric:tabular-nums;text-align:right}
.fila .dato.mal{color:var(--mal)}
.fila .cuando{flex:none;width:76px;color:var(--s);font-size:15px}
.cosa{min-height:86px;font-size:29px;font-weight:500;letter-spacing:-.028em}
.cosa small{font-size:15px;font-weight:400;letter-spacing:-.005em;margin-top:1px}
.punto{flex:none;width:32px;height:32px;border-radius:50%;border:1.5px solid var(--s);transition:background .25s,border-color .25s,transform .35s cubic-bezier(.2,.9,.25,1)}
.cosa[aria-pressed=true] .punto{background:var(--sol);border-color:var(--sol)}
.cosa:active .punto{transform:scale(.82)}
.cosa.espera .punto{animation:late .7s ease-in-out infinite alternate}
@keyframes late{to{transform:scale(.72)}}
.acciones{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
.accion{min-height:46px;padding:0 20px;border:1px solid var(--r);border-radius:23px;font-size:15px;transition:background .2s,color .2s,border-color .2s}
.accion:active,.accion.hecho{background:var(--t);border-color:var(--t);color:var(--f)}
.nota{margin:22px 0 0;font-size:15px;line-height:1.5;color:var(--s);max-width:34em}
.cifras{display:grid;grid-template-columns:1fr 1fr;gap:28px;padding:10px 0 20px;border-bottom:1px solid var(--r)}
.cifras b,.grande{display:block;font-size:46px;line-height:1.1;font-weight:500;letter-spacing:-.045em;font-variant-numeric:tabular-nums}
.cifras small{font-size:14px;color:var(--s)}
.cifras svg{display:block;width:100%;height:34px;margin-top:12px;overflow:visible}
.cifras path{fill:none;stroke:var(--t);stroke-width:1.5;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.avance{height:1.5px;background:var(--r);margin-top:9px}
.avance i{display:block;height:3px;transform:translateY(-1px);background:var(--t);border-radius:2px;transition:width .6s}
.avance i.alto{background:var(--mal)}
.camara{display:block;position:relative;width:100%;aspect-ratio:16/9;border-radius:14px;overflow:hidden;background:var(--r);margin-top:12px}
.camara img{width:100%;height:100%;object-fit:cover;display:block}
.charla{display:flex;flex-direction:column;gap:20px;max-width:660px;padding-top:28px;font-size:20px;line-height:1.42}
.charla div{white-space:pre-wrap;overflow-wrap:anywhere}
.charla .yo{color:var(--s)}
.charla .mal{color:var(--mal)}
.escribe{display:flex;align-items:center;gap:14px;max-width:660px;margin-top:32px;border-bottom:1.5px solid var(--t)}
.escribe input{flex:1;min-width:0;height:56px;border:0;border-radius:0;background:none;color:var(--t);font:inherit;font-size:20px;letter-spacing:inherit;padding:0;outline:0}
.escribe input::placeholder{color:var(--s);opacity:1}
.enviar{min-height:44px;font-size:16px;font-weight:500}
nav{position:fixed;z-index:5;inset:auto 0 0;display:flex;justify-content:space-between;padding:0 14px env(safe-area-inset-bottom);background:var(--f);border-top:1px solid var(--r)}
nav button{position:relative;height:60px;padding:0 9px;font-size:14.5px;color:var(--s)}
nav button[aria-current=page]{color:var(--t);font-weight:500}
nav button[aria-current=page]::after{content:"";position:absolute;left:50%;top:-4px;width:7px;height:7px;margin-left:-3.5px;border-radius:50%;background:var(--sol)}
@media(min-width:760px){
 .capa{padding-left:48px;padding-right:48px;padding-bottom:64px}
 nav{position:absolute;inset:env(safe-area-inset-top) 0 auto;justify-content:center;gap:10px;border:0;background:none;height:68px;width:max-content;margin:0 auto;padding:0}
 nav button{height:68px;padding:0 12px;font-size:15px}nav button[aria-current=page]::after{top:auto;bottom:14px}
 .app{position:relative}.frase{font-size:44px;line-height:1.14;margin-top:44px}.dia{height:172px;margin-top:36px}
 .dia .ahora{font-size:34px;top:8px;left:clamp(0px,calc(var(--p) - 42px),calc(100% - 92px))}.dia .marca.extra{display:block}
 .dos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 72px}h1{font-size:56px;margin-top:44px}.cifras b,.grande{font-size:60px}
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
    for (const [id, nombre] of VISTAS) { const b = el('button', '', nombre); b.dataset.id = id; b.onclick = () => this._ir(id); this._nav.append(b); }
    this.shadowRoot.append(st, el('div', 'app', el('div', 'capa', el('div', 'barra', menu, this._temp), this._cuerpo), this._nav));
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
    const sol = this._e('sun.sun'); if (sol) this.toggleAttribute('noche', sol.attributes.elevation < -2);
    const c = this._e(CLIMA); if (vivo(c)) poner(this._temp, `${Math.round(c.attributes.temperature)}°`);
    for (const f of this._pinta) { try { f(); } catch (e) { console.warn('casa-horizonte', e); } }
  }

  // ---- Piezas ----
  // Toda la fila enciende o apaga; mantenerla pulsada abre los detalles.
  _cosa(id, nombre, sitio) {
    const st = el('small'); const b = el('button', 'fila cosa', el('span', 'crece', nombre, st), el('span', 'punto'));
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
      b.setAttribute('aria-pressed', String(e.state === 'on')); poner(st, sitio); });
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
    const lee = (re) => { const x = ids.find((i) => re.test(`${i.translation_key || ''} ${i.entity_id}`) && vivo(this._e(i.entity_id))); return x && this._e(x.entity_id); };
    const falta = lee(/time_remaining|tiempo_restante/); const estado = lee(/(^| sensor\.\S*)(status|estado)/); const avance = lee(/progress|progreso/);
    const p = Number(avance?.state); const min = Math.round(Number(falta?.state));
    const texto = estado ? this._hass.formatEntityState?.(estado) || estado.state : ids.some((i) => vivo(this._e(i.entity_id))) ? 'En reposo' : 'Sin conexión';
    return { ids, min: min > 0 ? min : 0, p: p > 0 && p <= 100 ? p : 0, texto };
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
    const nev = el('small'); const nevera = el('button', 'fila cosa', el('span', 'crece', 'Nevera', nev)); nevera.onclick = () => this._detalle(NEVERA);
    this._pinta.push(() => { const e = this._e(NEVERA); poner(nev, vivo(e) ? (e.state === 'on' ? 'Con corriente' : 'Sin corriente') : 'Sin conexión'); });
    const lavS = el('small'); const lav = el('button', 'fila cosa', el('span', 'crece', 'Lavadora', lavS)); lav.onclick = () => this._ir('balcon');
    this._pinta.push(() => { const l = this._lavadora(); ver(lav, l); if (l) poner(lavS, l.min ? `Balcón, quedan ${l.min} min` : `Balcón, ${l.texto.toLowerCase()}`); });
    const acc = el('div', 'acciones', this._accion('scene.dormir', 'Dormir', 'turn_on'), this._accion('scene.encender', 'Encender', 'turn_on'));
    for (const [re, n] of [[/_llegue$/, 'Llegué'], [/_me_voy$/, 'Me voy'], [/_wake_up_routine$/, 'Despertar']]) { const id = Object.keys(this._hass?.states || {}).find((k) => k.startsWith('button.') && re.test(k)); if (id) acc.append(this._accion(id, n, 'press')); }
    const nota = el('p', 'nota'); this._pinta.push(() => { const f = [['switch.smart_switch_dd5a', 'el cargador'], ['switch.smart_switch_1a83', 'el air fryer']].filter(([id]) => !vivo(this._e(id))).map((x) => x[1]); ver(nota, f.length); poner(nota, `Sin conexión: ${f.join(' y ')}.`); });
    v.append(el('p', 'frase', saludo, resto), this._dia, el('div', 'dos',
      el('section', '', el('h2', '', 'Encendido y apagado'), this._cosa(LUZ, 'Luz', 'Cuarto'), this._cosa(ABANICO, 'Abanico', 'Cuarto'), this._cosa('switch.smart_switch_dd5a', 'Cargador', 'Escritorio'), this._cosa('switch.smart_switch_1a83', 'Air fryer', 'Cocina'), lav, nevera, acc, nota),
      el('section', '', el('h2', '', 'Agenda'), this._cajaAgenda)));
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
    const gr = el('span', 'grande'); const sub = el('p', 'nota'); sub.style.marginTop = '6px'; const i = el('i'); const av = el('div', 'avance', i); av.style.marginTop = '26px'; const datos = el('div'); let firma;
    const conecta = el('button', 'accion', 'Conectar lavadora'); conecta.onclick = () => this._navegar('/_my_redirect/config_flow_start?domain=midea'); const caja = el('div', 'acciones', conecta);
    this._pinta.push(() => { const l = this._lavadora(); ver(caja, !l); ver(av, l?.p);
      if (!l) { poner(gr, 'Lavadora'); poner(sub, 'Está en la red, pero falta iniciar sesión con la cuenta de su app.'); return; }
      poner(gr, l.min ? `${l.min} min` : l.texto); poner(sub, l.min ? `Lavadora, ${l.texto.toLowerCase()}` : 'Lavadora'); i.style.width = `${l.p}%`;
      const xs = l.ids.map((x) => this._e(x.entity_id)).filter((e) => vivo(e) && /^(sensor|binary_sensor|select)\./.test(e.entity_id)); const f = xs.map((e) => e.entity_id + e.state).join(); if (f === firma) return; firma = f;
      datos.replaceChildren(...xs.map((e) => { const b = el('button', 'fila', el('span', 'crece', (this._hass.formatEntityName?.(e, { type: 'entity' }) || e.attributes.friendly_name || e.entity_id)), el('span', 'dato', this._hass.formatEntityState?.(e) || e.state)); b.onclick = () => this._detalle(e.entity_id); return b; })); });
    v.append(el('h1', '', 'Balcón'), el('section', '', el('h2', '', 'Lavado'), gr, sub, av, caja, datos));
  }

  // ---- Familia ----
  _v_familia(v) {
    const lugar = (s) => (s === 'home' ? 'En casa' : s === 'not_home' ? 'Fuera' : s);
    const bat = (n, ...ids) => this._fila(n, () => { const e = ids.map((x) => this._e(x)).find(vivo); const p = parseFloat(e?.state); return vivo(e) && !Number.isNaN(p) && { dato: `${Math.round(p)} %`, sub: /última lectura/.test(e.state) ? 'Última lectura' : '', mal: p <= 20 }; }, () => this._detalle(ids.find((x) => vivo(this._e(x))) || ids[0]));
    // Tras reiniciar Home Assistant todas las marcas son la del arranque: no se muestran.
    const gente = (n, id) => this._fila(n, () => { const e = this._e(id); if (!vivo(e)) return null; const d = new Date(e.last_changed); const arranque = new Date(this._e('zone.home')?.last_changed || 0);
      return { dato: lugar(e.state), sub: d - arranque < 180000 ? '' : `Desde ${dia(d) === dia(new Date()) ? '' : `el ${d.toLocaleDateString('es-DO', { day: 'numeric', month: 'long' })}, `}${hora(d)}` }; }, () => this._detalle(id));
    const mapa = el('button', 'accion', 'Ver en el mapa'); mapa.onclick = () => this._navegar('/map');
    v.append(el('h1', '', 'Familia'), el('div', 'dos', el('section', '', el('h2', '', 'Dónde están'), gente('Tú', YO), gente('Mami', 'person.mami'), el('div', 'acciones', mapa)),
      el('section', '', el('h2', '', 'Baterías'), bat('iPhone', /^sensor\.iphone_de_[a-z]+_bateria_actual$/, /^sensor\.iphone_de_[a-z]+_battery_level_2$/), bat('Apple Watch', 'sensor.apple_watch_bateria', /^sensor\.iphone_de_[a-z]+1_watch_battery_level$/), bat('iPad', /^sensor\.ipad_de_[a-z]+_bateria_actual$/, /^sensor\.ipad_de_[a-z]+_battery_level$/), bat('iPad 6.ª generación', 'sensor.ipad_sexta_generacion_bateria'), bat('Celular de Mami', 'sensor.mami_bateria_actual', 'sensor.25028rn03l_battery_level'))));
  }

  // ---- Sistema ----
  _grafica(id, nombre, serie) {
    const b = el('b'); const ns = 'http://www.w3.org/2000/svg'; const svg = document.createElementNS(ns, 'svg'); svg.setAttribute('viewBox', '0 0 100 34'); svg.setAttribute('preserveAspectRatio', 'none'); svg.setAttribute('aria-hidden', 'true'); const p = document.createElementNS(ns, 'path'); svg.append(p); let ultimo;
    const caja = el('div', '', b, el('small', '', nombre), svg);
    this._pinta.push(() => { const e = this._e(id); const n = Number(e?.state); ver(caja, vivo(e)); if (!vivo(e) || Number.isNaN(n)) return; poner(b, n >= 100 ? String(Math.round(n)) : n.toFixed(1)); if (e.last_updated !== ultimo) { ultimo = e.last_updated; serie.push(n); if (serie.length > 60) serie.shift(); }
      const mx = Math.max(1, ...serie); p.setAttribute('d', serie.length > 1 ? serie.map((y, i) => `${i ? 'L' : 'M'}${((i / (serie.length - 1)) * 100).toFixed(1)} ${(33 - (y / mx) * 32).toFixed(1)}`).join('') : 'M0 33L100 33'); });
    return caja;
  }

  _v_sistema(v) {
    const uso = (n, id) => { const i = el('i'); const d = el('span', 'dato'); const f = el('button', 'fila', el('span', 'crece', n, el('div', 'avance', i)), d); f.onclick = () => this._detalle(id);
      this._pinta.push(() => { const e = this._e(id); const p = Number(e?.state); ver(f, vivo(e)); poner(d, `${Math.round(p)} %`); i.style.width = `${p}%`; i.className = p >= 85 ? 'alto' : ''; }); return f; };
    const anterior = el('button', 'accion', 'Panel anterior'); anterior.onclick = () => this._navegar('/dashboard-casa/panorama');
    const cifras = el('div', 'cifras', this._grafica('sensor.docsis_velocidad_de_descarga', 'Mbps de bajada', this._baja), this._grafica('sensor.docsis_velocidad_de_subida', 'Mbps de subida', this._sube)); this._pinta.push(() => ver(cifras, vivo(this._e('sensor.docsis_velocidad_de_descarga'))));
    v.append(el('h1', '', 'Sistema'), el('div', 'dos', el('section', '', el('h2', '', 'Internet'), cifras,
      this._fila('Conexión', () => { const e = this._e('binary_sensor.docsis_estado_wan'); return e && { dato: e.state === 'on' ? 'Conectada' : e.state === 'off' ? 'Sin internet' : 'El router no da el dato', mal: e.state === 'off' }; }), el('h2', '', 'Encender a distancia'), el('div', 'acciones', this._accion('button.pc_principal', 'PC principal', 'press'), this._accion('button.homelab', 'Servidor de casa', 'press'))),
    el('section', '', el('h2', '', 'Servidores'), uso('Datacenter, procesador', 'sensor.homelab_datacenter_cpu'), uso('Datacenter, memoria', 'sensor.homelab_datacenter_ram'), uso('Casa, procesador', 'sensor.homelab_home_cpu'), uso('Casa, memoria', 'sensor.homelab_home_ram'),
      this._fila('Servicios activos', () => { const a = this._e('sensor.homelab_lxc_activos'); const b = this._e('sensor.homelab_docker_activos'); return vivo(a) && vivo(b) && { dato: String(Number(a.state) + Number(b.state)) }; }), el('div', 'acciones', anterior))));
  }

  // ---- Karen ----
  _v_karen(v) {
    const caja = el('div', 'charla'); caja.setAttribute('aria-live', 'polite'); const inp = el('input'); inp.placeholder = 'Escríbele'; inp.setAttribute('aria-label', 'Mensaje para Karen'); inp.autocomplete = 'off'; inp.enterKeyHint = 'send';
    const f = el('form', 'escribe', inp, el('button', 'enviar', 'Enviar'));
    const dibuja = () => { caja.replaceChildren(...(this._charla.length ? this._charla.map((m) => el('div', m.q, m.t)) : [el('div', 'yo', 'Pregúntale por tu día, tus notas o la casa.')])); if (this._charla.length) f.scrollIntoView({ block: 'end' }); };
    f.onsubmit = async (ev) => { ev.preventDefault(); const t = inp.value.trim(); if (!t || this._pensando) return; inp.value = ''; this._pensando = true; const r = { q: '', t: 'Pensando…' }; this._charla.push({ q: 'yo', t }, r); dibuja();
      try { const x = await this._hass.callWS({ type: 'conversation/process', text: t, language: 'es', agent_id: 'conversation.karen', conversation_id: this._cid || null }); this._cid = x.conversation_id; r.t = x.response?.speech?.plain?.speech || 'No recibí respuesta.'; } catch (_) { r.q = 'mal'; r.t = 'Karen no respondió. Prueba otra vez.'; }
      this._pensando = false; if (this._vista === 'karen') dibuja(); };
    v.append(el('h1', '', 'Karen'), caja, f); dibuja();
  }
}
if (!customElements.get('casa-horizonte')) customElements.define('casa-horizonte', CasaHorizonte);
