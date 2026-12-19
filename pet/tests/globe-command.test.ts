import {expect, test} from 'vitest';
import {globeCommand} from '../shared/globe-command';

test('allows only named camera, layer and pass commands', () => {
  expect(globeCommand('Llévame a Santo Domingo.')).toEqual({kind: 'open', place: 'Santo Domingo'});
  expect(globeCommand('Activa la capa de sismos')).toEqual({kind: 'layer', layer: 'earthquakes', enabled: true});
  expect(globeCommand('desactiva capa clima')).toEqual({kind: 'layer', layer: 'weather-radar', enabled: false});
  expect(globeCommand('Próximo pase de ISS sobre Santo Domingo')).toEqual({kind: 'pass', name: 'ISS', place: 'Santo Domingo'});
  expect(globeCommand('llévame a https://example.com')).toBeUndefined();
  expect(globeCommand('activa capa pago')).toBeUndefined();
});
