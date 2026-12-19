// Harness only. No automatic plugin discovery or channel access.
import {ownerReadHandler} from '../integrations/openclaw-calendar/index.mjs';

export function registerRouter(api, dispatch, policy) {
  if (api.pluginConfig?.preRouter !== true) return;
  if (api.pluginConfig.directAgendaRead === true) throw new Error('Dos rutas de agenda activas');
  const failure = () => {
    const stamp = new Intl.DateTimeFormat('es-DO', {
      timeZone: 'America/Santo_Domingo', dateStyle: 'short', timeStyle: 'short',
    }).format(new Date());
    return `Router · ${stamp} America/Santo_Domingo\nNo pude resolver la consulta.`;
  };
  api.on('before_dispatch', ownerReadHandler(async content => {
    const result = await dispatch(content);
    if (result?.origin === 'agente') return;
    if (!['agenda', 'memoria', 'web'].includes(result?.origin)) throw new Error('Ruta inválida');
    return {text: result.text};
  }, policy, failure));
}
