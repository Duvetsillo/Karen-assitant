function normalize(input: string) {
  return input.trim().toLocaleLowerCase('es').normalize('NFD')
    .replace(/\p{M}/gu, '').replace(/^[¿¡]+|[.!?]+$/g, '').trim();
}

export function stopVoiceCommand(input: string) {
  return /^(?:para|parar|detente|detener|silencio)(?:,? (?:karen|por favor))?$/.test(normalize(input));
}

export function localTurn(input: string, now = new Date()): string | null {
  if (stopVoiceCommand(input)) return null;
  const command = normalize(input);
  if (/^(?:(?:dime|dame) la hora|que hora es)$/.test(command)) {
    return 'Son las ' + new Intl.DateTimeFormat('es-DO', {hour: 'numeric', minute: '2-digit'}).format(now) + '.';
  }
  return 'Estoy en modo local temporal. El Core y la memoria no están disponibles desde este perfil.';
}
