// No remote payload, URL or credential belongs in a persisted transport error.
export function failureState(status, previous = 0, now = Date.now()) {
  const attempts = Math.min(16, Math.max(0, previous) + 1);
  return {attempts, nextAt: now + Math.min(900000, 15000 * 2 ** (attempts - 1)),
    authorization: status === 401 || status === 403,
    review: [400, 409, 413, 422].includes(status),
    notice: [401,403].includes(status) ? 'Autorización caducada o revocada. Se conserva la cola; revisa el alcance.' :
      [400,409,413,422].includes(status) ? 'Lote rechazado o cuota alcanzada. Captura pausada; revisa los datos sin borrar la cola.' :
      'Servidor sin confirmar. Se conserva la cola y se espacian los reintentos; puedes reintentar manualmente.'};
}
