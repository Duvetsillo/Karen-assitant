// Único recurso registrado en Home Assistant. Lee la versión sin caché para que
// los cambios de panel.js lleguen a todas las pantallas sin tocar los recursos.
(async () => {
  let v = 0;
  try { v = (await (await fetch('/local/casa/version.json', { cache: 'no-store' })).json()).v; } catch (_) { /* sin red: vale la copia guardada */ }
  await import(`/local/casa/panel.js?v=${v}`);
})();
