# Local LLM integration v0.3

Development-only, single-response collection using the Ollama HTTP API.
No external Python SDK or paid API key is required.

## Windows setup

Install Ollama from https://ollama.com/download/windows if not installed.
Quit the Ollama tray application, then set these user environment variables
and restart Ollama from the Start menu:

    [Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")
    [Environment]::SetEnvironmentVariable("OLLAMA_HOST", "127.0.0.1:11434", "User")

Open a fresh PowerShell window and verify:

    ollama --version
    ollama pull qwen2.5:7b
    ollama list
    Invoke-RestMethod http://127.0.0.1:11434/api/version

Check the server log for confirmation that cloud features are disabled.
Downloading model weights requires internet access; local inference does not
require a cloud account. Do not use a cloud model or expose the local API to
the network. The adapter's loopback-only transport, no-proxy/no-redirect
policy and installed GGUF checks are additional guards, not proof of server
isolation. The operator is responsible for local-only Ollama configuration.

Official references:
- https://docs.ollama.com/windows
- https://docs.ollama.com/faq
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/api/tags
- https://ollama.com/library/qwen2.5:7b

## First development answer

From the repository root:

    .\.venv\Scripts\python.exe -m orthoeval.collect data/ORTHO-001.json docs/ORTHO-001_reference.json --condition A --model qwen2.5:7b
    ollama ps

Each call starts a fresh one-message conversation. The adapter uses only the
scenario text and question; no reference, condition label or rubric is sent
to the API. Model options default to temperature 0, seed 42, context 4096,
and output limit 1024. These are provisional engineering defaults, not an
approved experiment configuration. Identical settings do not guarantee
identical responses on different hardware or runtime versions.

The run is saved under results/raw/<run-id>/run.json, ignored by Git.
It contains a ModelResponse and a receipt with model tag and digest, Ollama
version, options, timestamps, and available token/timing metadata. The model
digest is checked before and after the request. The response and receipt are
written together; existing run directories are not overwritten.

To prepare the response for the v0.2 human-review CLI, substitute the exact
path printed by the collector:

    $run = Get-Content -Raw -Encoding UTF8 "results/raw/<run-id>/run.json" | ConvertFrom-Json
    $run.response | ConvertTo-Json -Depth 10 | Set-Content results/raw/response.json -Encoding UTF8

See EVALUATION_WORKFLOW.md for the subsequent template and scoring commands.
Use only synthetic data. No patient care, automatic judge or held-out
evaluation is supported in this release.

## Failure handling and limits

Non-stop or empty responses, mismatched model tags/digests and unavailable
local models fail rather than becoming completed response records. A
socket timeout and response size limit are set; the timeout is not a
guaranteed total wall-clock deadline. Failed attempts are not yet persisted
to a run manifest. No retries are performed by the collector. A later
experiment runner must record all attempted runs, including failures and
truncations, and use predeclared handling rules to avoid selection bias.

Network-free tests use an injected mock transport; actual GPU inference
requires a separate live smoke test on the user's machine.
