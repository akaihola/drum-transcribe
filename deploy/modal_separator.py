"""The separation service (separator.py) as a Modal web endpoint on a T4
graphics card: the cloud web app's `modal` backend. Same request, same
answer, plus Modal's proxy auth: a request without the Modal-Key and
Modal-Secret headers is refused before a container starts. Deploy steps in
docs/operations.md:

    uvx --with fastapi modal deploy deploy/modal_separator.py

Modal answers a request that runs past 150 s with a redirect to wait on;
the web app's client follows it (split.py).
"""

import asyncio
from pathlib import Path

import fastapi  # ty: ignore[unresolved-import]  # at deploy time only
import modal  # ty: ignore[unresolved-import]

image = (modal.Image.debian_slim(python_version="3.12")
         .apt_install("ffmpeg")
         .pip_install("torch==2.14.0", "torchaudio==2.11.1", "demucs==4.1.0",
                      "beat-this==1.1.0", "soundfile==0.14.0", "fastapi[standard]")
         .env({"TORCH_HOME": "/models"})
         .run_commands("python -c \"from demucs.pretrained import get_model; get_model('htdemucs')\"",
                       "python -c \"from beat_this.inference import File2Beats; "
                       "File2Beats('final0', device='cpu')\"")
         .add_local_file(Path(__file__).with_name("separator.py"), "/root/separator.py")
         .add_local_file(Path(__file__).with_name("progressive.py"), "/root/progressive.py"))
app = modal.App("drum-transcribe-separator", image=image)


@app.function(gpu="T4", timeout=900,
              secrets=[modal.Secret.from_name("drum-transcribe-separator")])
@modal.fastapi_endpoint(method="POST", requires_proxy_auth=True)
async def separate(request: fastapi.Request):
    import separator  # the file added to the image above

    status, answer = await asyncio.to_thread(
        separator.handle, request.headers.get("authorization", ""), await request.body())
    return fastapi.responses.JSONResponse(answer, status_code=status)
