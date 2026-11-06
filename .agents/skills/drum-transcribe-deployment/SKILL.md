---
name: drum-transcribe-deployment
description: Deploy or troubleshoot the drum-transcribe cloud app from atom.
---

# Drum-transcribe deployment

Read [cloud operations](../../../docs/operations.md) and [GPU workers](../../../docs/gpu-workers.md) before deploying. Work on atom under the current SSH instructions.

On 2026-11-06, atom's Scaleway CLI 2.60.0 `container container update --help` reported `secret-environment-variables.{key}`. Its parser rejected the documented `.0.key` syntax before making the update. Keyed secret updates have not yet been tested on the live container; check the installed CLI's help and verify the result without exposing values.
