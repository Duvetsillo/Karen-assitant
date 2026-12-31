"""Turns raw activations into one compact frame per token. Pure numpy, no model needed.

Nothing here is synthetic: a unit is listed only when its own value says so.
- Neurons (dense layers): |activation| above the layer's usual 99.5th percentile,
  a running average, so quiet tokens light fewer neurons and busy ones more.
- Experts (MoE layers): exactly the experts the router chose, with their weight.
"""
import base64

import numpy as np

QUANTILE = .995
MEMORY = 1 / 48
CAP = 200     # per layer in the frame; the count always reports every lit unit


class Activity:
    def __init__(self):
        self.reference, self.average = {}, {}

    def neurons(self, layer, values):
        size = np.abs(values)
        rank = max(1, round(size.size * (1 - QUANTILE)))
        threshold = float(np.partition(size, -rank)[-rank])
        usual = self.reference.get(layer, threshold)
        lit = np.flatnonzero(size >= usual) if usual > 0 else np.empty(0, int)
        total = int(lit.size)
        if total > CAP:
            lit = lit[np.argpartition(size[lit], -CAP)[-CAP:]]
        strength = np.clip((size[lit] / usual - 1) / 3, 0, 1) if total else np.empty(0)   # 4x usual = full
        mean = float(size.mean())
        level = mean / (2 * self.average.get(layer, mean) or 1)
        self.reference[layer] = usual + (threshold - usual) * MEMORY
        self.average[layer] = self.average.get(layer, mean) * (1 - MEMORY) + mean * MEMORY
        return lit, strength, min(1., level), total

    @staticmethod
    def experts(probabilities, chosen):
        weight = np.clip(probabilities[chosen], 0, 1)
        total = float(weight.sum()) or 1.
        # Level: how concentrated the choice is on its favourite expert.
        return chosen, weight / total, float(weight.max() / total), int(chosen.size)


def pack(layers):
    """[(ids, strengths, level, total)] -> base64: level u8, n u8, ids u16le, strengths u8."""
    parts = []
    for ids, strength, level, _ in layers:
        parts += [bytes([round(level * 255), len(ids)]), np.asarray(ids, '<u2').tobytes(),
                  np.maximum(1, np.round(np.asarray(strength) * 255)).astype('u1').tobytes()]
    return base64.b64encode(b''.join(parts)).decode()
