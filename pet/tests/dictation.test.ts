import {expect, test, vi} from 'vitest';
import {DictationPreview, turnSilence} from '../src/voice/dictation';

test('partial hypotheses stay serial and disappear after cancellation', async () => {
  const preview = new DictationPreview();
  const show = vi.fn();
  const decode = vi.fn(async () => 'Dime el estado de');
  preview.update(2000, decode, show);
  expect(decode).not.toHaveBeenCalled();
  preview.update(2400, decode, show);
  preview.update(5600, decode, show);
  await vi.waitFor(() => expect(show).toHaveBeenCalledOnce());
  expect(decode).toHaveBeenCalledOnce();
  expect(turnSilence(preview.text)).toBeGreaterThan(turnSilence('Hola.'));
  await preview.stop(vi.fn());
  preview.update(9000, decode, show);
  expect(decode).toHaveBeenCalledOnce();
});
