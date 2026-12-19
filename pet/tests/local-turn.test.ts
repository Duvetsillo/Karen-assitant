import {expect, test} from 'vitest';
import {localTurn} from '../shared/local-turn.js';

test('limits local replies to supported local commands', () => {
  expect(localTurn('¡Detente, por favor!')).toBeNull();
  expect(localTurn('¡Detente Karen!')).toBeNull();
  expect(localTurn('¿Qué hora es?', new Date('2026-12-19T12:30:00Z'))).toMatch(/^Son las /);
  expect(localTurn('Guarda mis datos')).toMatch(/memoria no/);
});
