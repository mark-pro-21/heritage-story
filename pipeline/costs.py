"""Cost estimation for Workers AI FLUX.2 klein 4B, from the published per-tile rates.

These are ESTIMATES. They use the published rates and an assumed tiling rule (ceil of each dimension
divided by 512). Cloudflare does not state a rounding rule for non-512 sizes on the pages checked, so
the real bill may differ. Measured numbers, if any, come from the dashboard and must be recorded
separately in COSTS.md.

Sources: Cloudflare pricing page (per-tile rates for @cf/black-forest-labs/flux-2-klein-4b)
and the Workers AI neuron price ($0.011 per 1,000 neurons).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

TILE_PX = 512
OUTPUT_TILE_NEURONS = 26.05
INPUT_TILE_NEURONS = 5.37
USD_PER_NEURON = 0.011 / 1000

TILING_RULE = "ceil(width/512) * ceil(height/512) per image (assumed; not stated by Cloudflare)"


@dataclass(frozen=True)
class CostEstimate:
    output_tiles: int
    input_tiles: int
    neurons: float
    usd: float
    tiling_rule: str = TILING_RULE

    def as_dict(self) -> dict:
        return {
            "output_tiles": self.output_tiles,
            "input_tiles": self.input_tiles,
            "neurons_estimate": round(self.neurons, 2),
            "cost_usd_estimate": round(self.usd, 6),
            "tiling_rule": self.tiling_rule,
        }


def tiles_for(width: int, height: int) -> int:
    return math.ceil(width / TILE_PX) * math.ceil(height / TILE_PX)


def estimate_generation(width: int, height: int, reference_sizes: list[tuple[int, int]] | tuple = ()) -> CostEstimate:
    """Estimate one generation call: one output image plus any reference inputs."""
    out_tiles = tiles_for(width, height)
    in_tiles = sum(tiles_for(w, h) for w, h in reference_sizes)
    neurons = out_tiles * OUTPUT_TILE_NEURONS + in_tiles * INPUT_TILE_NEURONS
    return CostEstimate(
        output_tiles=out_tiles,
        input_tiles=in_tiles,
        neurons=neurons,
        usd=neurons * USD_PER_NEURON,
    )
