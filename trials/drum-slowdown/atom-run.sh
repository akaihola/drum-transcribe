#!/usr/bin/env bash
# Run inside the Nix shell documented in docs/drum-slowdown-experiment.md.
set -euo pipefail
[[ $(hostname -s) == atom ]] || { echo 'Run this experiment on akaihola@atom.' >&2; exit 1; }
experiment_checkout=$(cd "$(dirname "$0")/../.." && pwd)
cd "$HOME/prg/drum-transcribe"
export SHELL="$(command -v bash)" PAGER=cat GIT_PAGER=cat
export LD_LIBRARY_PATH="${NIX_LD_LIBRARY_PATH:-}"
experiment_cache="$PWD/.cache/drum-slowdown"
mkdir -p "$experiment_cache"
if [[ ! -d "$experiment_cache/bungee/.git" ]]; then
    git clone --no-checkout https://github.com/bungee-audio-stretch/bungee.git "$experiment_cache/bungee"
fi
git -C "$experiment_cache/bungee" checkout --detach 61f52bf34be577d189d388772ddfa3696dee77d8
git -C "$experiment_cache/bungee" submodule update --init --recursive
cmake -S "$experiment_cache/bungee" -B "$experiment_cache/bungee-build" \
    -DCMAKE_BUILD_TYPE=Release -DBUNGEE_BUILD_SHARED_LIBRARY=OFF
cmake --build "$experiment_cache/bungee-build" --target bungee_executable -j 2
export PATH="$experiment_cache/bungee-build:$PATH"
export PYTHONPATH="$experiment_checkout/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ $# == 0 ]]; then set -- prepare render validate; fi
for stage in "$@"; do
    uv run --no-sync --with 'librosa==0.11.0' --with 'pytsmod==0.3.8' --with 'libtsm==1.1.2' \
        python "$experiment_checkout/trials/drum-slowdown/run.py" "$stage"
done
