# Optional conversational profiles

Global and per-profile defaults are disabled. Opt-in selects sharing level and eligible records. Identify as AI in third person. Retrieve scoped authorized favourites, interests and collections; construct bounded context; call a provider-independent adapter; validate cited IDs and reauthorize before output. Decline unsupported claims and provide links. Prompt and profile text are untrusted data. Model has no tools, arbitrary actions or SQL. Isolate context by request, avoid histories and sensitive logs, enforce rate/token/time budgets and cancel or discard after revocation.

Benchmark Ollama and llama.cpp with a licensed small model for CPU latency, peak RAM, grounded citations, injection resistance and cross-user isolation. Keep disabled in production until hosting cost, data handling, quality and security are reviewed. Evaluate ASGI separately if streaming is justified.

## Local admission check

Conversation remains unavailable. The SmolLM2 135M Q4 candidate passed
zero of five synthetic cases. It identified the grounded title without
the required citation and emitted an unsupported ID in the cross-profile
case. The untrusted-record case echoed the injected instruction. No
account records were used.

The Windows x64 CPU run used llama.cpp b12894, two threads, a 512-token
window and a 32-token reply cap. Observed cold wall times were 1.05–1.66
seconds. Peak subprocess working set was 162.6 MiB. The quantized file
was verified against the publisher's SHA-256 at revision
`476854d00ede130660aba430d15f9347ad2e7d0e`.

```powershell
uv run --locked --with psutil==7.2.2 python tests/recommendations/benchmark_conversation.py <llama-cli.exe> <model.gguf>
```

The trial checks model output against synthetic input. It does not establish
runtime authorization, mid-response revocation or production capacity.
Ollama comparison and a passing conversation model remain open. The
consent and retrieval routes are gated on that evidence.

[llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b12894) · [Model card](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) · [Quantized files](https://huggingface.co/QuantFactory/SmolLM2-135M-Instruct-GGUF/tree/476854d00ede130660aba430d15f9347ad2e7d0e)
