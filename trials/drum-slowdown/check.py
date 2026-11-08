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

# Regression: an engine must not turn an empty result into a successful silent tail.
from unittest.mock import patch

import run

with patch.object(run, "command"), patch.object(run.sf, "read", return_value=(np.zeros((0, 2)), SR)):
    try:
        run.stretch(np.ones((1200, 2)) * 0.2, 3000, "rubberband-r3")
    except ValueError:
        pass
    else:
        raise AssertionError("Empty engine result was accepted")

# Regression: smoothing must happen outside the protected attack.
constant = np.full((SR, 2), 0.8)
with patch.object(run, "stretch", side_effect=lambda data, length, engine: np.zeros((length, 2))):
    joined = sliced(constant, [SR // 2], "tail-stretch")
    boundary = round((SR // 2) / RATE) - round(.005 * SR)
    assert abs(joined[boundary, 0] - joined[boundary-1, 0]) < .01
    assert abs(joined[round(.035*SR), 0] - joined[round(.035*SR)-1, 0]) < .01
print("Empty engine output rejected; attack/tail and slice joins are continuous")

if "--detectors" in __import__("sys").argv:
    import tempfile
    from pathlib import Path

    import soundfile as sf
    recording = np.zeros((2*SR, 2))
    hit_times = [.25, .725, 1.23]
    for t in hit_times:
        burst = np.random.default_rng(7).uniform(-.7, .7, round(.03*SR)) * np.linspace(1, 0, round(.03*SR))
        burst[0] = .8
        index = round(t*SR)
        recording[index:index+len(burst)] = burst[:, None] * np.array([1, .5])
    late = [round(SR*t) for t in [t+.015 for t in hit_times]]
    maps = {"late markers": run.refine_onsets(recording, late),
            "early markers": run.refine_onsets(recording, [round(SR*(t-.005)) for t in hit_times])}
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "hits.wav"
        sf.write(source, recording, SR, subtype="FLOAT")
        for detector in ["aubio", "librosa"]:
            maps[detector] = run.refine_onsets(recording, run.detect(recording, source, detector))
    for name, markers in maps.items():
        result = sliced(recording, markers, "silence")
        peaks = np.flatnonzero(result[:, 0] == .8)
        expected = np.rint(np.array(hit_times)*SR/RATE).astype(int)
        assert len(peaks) == 3, (name, markers, peaks)
        selected = list(range(3)) if name.endswith("markers") else [
            i for i, t in enumerate(hit_times) if any(abs(m/SR-t) < .06 for m in markers)]
        assert len(selected) >= 2, (name, markers)
        errors = [min(abs(peaks-expected[i]))/SR*1000 for i in selected]
        assert max(errors) < 15, (name, markers, peaks, expected)
        print(name, "covered", len(selected), "of 3 hits; timing errors ms:", errors)

