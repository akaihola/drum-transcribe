"""Small synthetic timing check; no models or source recording required."""

import numpy as np
from run import RATE, SR, sliced  # ty: ignore[unresolved-import]  # sibling experiment script

recording = np.zeros((SR, 2))
onsets = [round(SR * t) for t in [0.1, 0.325, 0.73]]
for onset in onsets:
    recording[onset:onset + 30, 0] = np.linspace(0.8, 0.1, 30)
    recording[onset:onset + 30, 1] = np.linspace(0.4, 0.05, 30)
for policy in ["silence", "tail-loop"]:
    result = sliced(recording, onsets, policy)
    assert result.shape == (round(SR / RATE), 2)
    for onset in onsets:
        target = round(onset / RATE)
        np.testing.assert_array_equal(result[target:target + 30], recording[onset:onset + 30])
    print(f"{policy}: unequal stereo attacks retain exact samples at scaled, off-grid offsets")
for onsets in [[], [round(SR * 0.999)]]:
    assert np.isfinite(sliced(recording, onsets, "tail-loop")).all()
print("No-onset and short-final-slice cases remain finite; output length is exactly 2.5x")
