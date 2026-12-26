import { describe, expect, it } from 'vitest';
import { SpeechPrivacy } from '../shared/speech-privacy';
import { speechPhrases } from '../src/voice/replies';
import { defaults, validateSettings } from '../shared/settings';

const spoken = (reply: string, prompt: string | undefined, tool = false) => {
  const privacy = new SpeechPrivacy();
  privacy.review(reply, prompt, tool);
  return speechPhrases(reply, 240, 70, 40).map(phrase => privacy.allows(phrase));
};
describe('qué puede decir una voz de internet', () => {
  it.each([
    ['Estoy muy bien, gracias. ¿Qué te apetece hacer?', '¿Cómo estás?'],
    ['**¡Hola, Dayver!** Aquí estoy, lista para ayudarte con lo que quieras. Tómate un respiro.', 'Hola Karen'],
    ['Un agujero negro es una región con tanta gravedad que ni la luz escapa.', '¿Qué es un agujero negro?'],
  ])('sale lo corriente: %s', (reply, prompt) => expect(spoken(reply, prompt)).not.toContain(false));
  it.each([
    ['Tienes dos eventos: Proyecto y No More Sugar.', '¿Qué tengo hoy?'],
    ['Nada más por hoy, puedes descansar.', '¿Qué hay en mi agenda?'],
    ['Te escribió el banco sobre un pago.', '¿Algo nuevo?'],
    ['Claro, ella te espera con Ana en la entrada.', '¿Y ella?'],
    ['Está en la calle Duarte.', '¿Dónde queda?'],
    ['Son 1.250 en total.', '¿Cuánto es?'],
    ['Tu mamá está bien.', '¿Cómo está?'],
    ['A las 5:25 toca descansar.', '¿Cuándo paro?'],
    ['Escríbele a ana@example.com', '¿A quién?'],
    ['Te gusta el café fuerte.', '¿Cómo lo tomo?'],
  ])('se queda en el PC: %s', (reply, prompt) => expect(spoken(reply, prompt)).not.toContain(true));
  it('se queda en el PC si usó una herramienta o no se sabe qué se pidió', () => {
    expect(spoken('Todo tranquilo.', '¿Cómo va todo?', true)).toEqual([false]);
    expect(spoken('Todo tranquilo.', undefined)).toEqual([false]);
  });
  it('la frase inocente de una respuesta privada tampoco sale', () => {
    expect(spoken('Todo está bajo control y puedes estar tranquilo. Mañana tienes una cita con el médico a primera hora.', 'Hola'))
      .toEqual([false, false]);
  });
  it('lo que sigue a una respuesta privada se queda en el PC un rato', () => {
    let now = 0;
    const privacy = new SpeechPrivacy(() => now);
    privacy.review('Tienes una cita.', '¿Qué tengo?', true);
    expect(privacy.review('Después quedas libre.', '¿Y después?', false)).toBe(false);
    now = 6 * 60_000;
    expect(privacy.review('Estoy bien.', '¿Cómo estás?', false)).toBe(true);
  });
  it('nunca sale un texto que nadie revisó', () => expect(new SpeechPrivacy().allows('Hola')).toBe(false));
  it('viene apagada y solo acepta voces conocidas', () => {
    expect(defaults.cloudVoice).toBe('off');
    expect(validateSettings({ cloudVoice: 'salome' }).cloudVoice).toBe('salome');
    expect(validateSettings({ cloudVoice: 'otra' as 'off' }).cloudVoice).toBe('off');
  });
});
