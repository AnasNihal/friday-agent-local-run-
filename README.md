# Project FRIDAY — Local AI Voice Assistant

**A privacy-first AI agent that turns natural-language instructions into real actions on your machine.**

FRIDAY is a privacy-focused macOS assistant built around [Ollama](https://ollama.com). Its model and tools run locally by default; live news and explicitly allowed URL previews use the internet.

`ai` · `ai-agents` · `automation` · `local-first` · `python`

---

## Table of Contents

- [Overview](#overview)
- [Stack](#stack)
- [Project Structure](#project-structure)
- [Install](#install)
- [Run the Working MVP](#run-the-working-mvp)
- [Local Speech-to-Text](#local-speech-to-text)
- [World Intelligence](#world-intelligence)
- [Project Progress](#project-progress)
- [Safety](#safety)
- [Configuration](#configuration)
- [License](#license)

---

## Overview

FRIDAY is designed around a simple boundary: **everything runs locally by default.**

- The reasoning model runs through Ollama on your machine.
- Tools are exposed over a local MCP server, not a remote API.
- Speech-to-text and text-to-speech targets are local models, not cloud services.
- Memory is a plain JSON profile plus local notes — inspectable, editable, and yours.

The default MVP uses `qwen2.5:7b` and needs no API keys to run.

## Stack

| Component | Default |
|---|---|
| **Brain** | Ollama, model `qwen2.5:7b` |
| **MCP tools** | Official Python SDK over local Streamable HTTP |
| **STT** | Local Faster-Whisper (`base.en`) |
| **TTS** | Local Piper (`en_US-lessac-medium`) |
| **Memory** | Explicit JSON profile + local notes |

## Project Structure

```
friday-agent-local-run/
│
├── friday/              # Core agent package
├── scripts/             # Utility scripts (e.g. microphone test)
├── tests/               # Test suite
│
├── agent_friday.py      # Console, voice-input, diagnostics, and memory commands
├── server.py            # Standalone MCP tool server
├── main.py              # Application entry point
│
├── .env.example         # Environment variable template
├── .python-version      # Pinned Python version
├── pyproject.toml       # Project metadata & dependencies
├── uv.lock              # Locked dependency versions
└── README.md
```

## Install

**Prerequisites:** Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
# Clone the repository
git clone https://github.com/AnasNihal/friday-agent-local-run-.git
cd friday-agent-local-run-

# Install dependencies
uv sync

# Start Ollama and pull the default model
ollama serve
ollama pull qwen2.5:7b

# Set up environment variables
cp .env.example .env
```

No API keys are needed for the default configuration.

## Run the Working MVP

Console mode is the primary debugging path — it needs no microphone, LiveKit, or TTS:

```bash
uv run agent_friday.py console
```

Try prompts like:

```text
What is my battery percentage?
Open Spotify
Search YouTube for humanoid robots
Make a note about buying coffee
What time is it?
```

The MCP server can also run independently in another terminal:

```bash
uv run server.py
```

The default endpoint is `http://127.0.0.1:8000/mcp`. FRIDAY binds only to loopback. Streamable HTTP is the recommended transport; the older SSE transport remains available for clients that require it, and `stdio` is available for MCP hosts that launch FRIDAY as a subprocess. The SDK documentation describes Streamable HTTP as the replacement for the older HTTP+SSE transport and recommends local loopback binding for local servers ([transport guide](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-03-26/basic/transports.mdx), [Python SDK run guide](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/run/index.md)).

Run a local setup check at any time:

```bash
uv run agent_friday.py doctor
```

The check reports Ollama, microphone and speech dependencies, and whether the configured MCP transport is available.

## Local Speech-to-Text

Phase 2A adds microphone input via local Faster-Whisper. Voice adapters are optional so console mode stays fast and dependency-light:

```bash
uv sync --extra voice
```

The default model is `base.en`, configurable with `WHISPER_MODEL`. The first transcription may download the model into Faster-Whisper's local cache — no API key required.

**Test the microphone and transcription independently:**

```bash
uv run --extra voice python scripts/test_microphone.py
```

**Run voice input mode:**

```bash
uv run --extra voice agent_friday.py voice-input
```

This records until a short silence, transcribes locally, and sends the text through the existing FRIDAY → Ollama → tool pipeline. Responses are printed. To also speak them locally, install Piper and an ONNX voice model, set `PIPER_BIN` and `PIPER_MODEL`, then set `TTS_ENABLED=true`. Piper uses the model and output-file command-line options; playback uses the system audio player. Press `Ctrl-C` to exit.

Microphone timing and Whisper runtime are configurable with `MIC_SILENCE_DURATION`, `MIC_SPEECH_TIMEOUT`, `MIC_MAX_RECORDING_DURATION`, `MIC_ENERGY_THRESHOLD`, `STT_LANGUAGE`, `STT_DEVICE`, and `STT_COMPUTE_TYPE` in `.env`.

**Tool-call diagnostics:**

```bash
DEBUG_TOOLS=true uv run agent_friday.py console
```

This logs the selected tool name and coarse payload summaries for diagnostics. User text, argument values, tool results, and request URLs are omitted from debug logs. News errors report an error category instead of a raw request exception. Live system questions are never answered from model knowledge — if Ollama declines a tool call, FRIDAY falls back to a deterministic safety path and still returns the real tool result.

> **macOS microphone permissions:** if input is denied, enable Terminal under `System Settings → Privacy & Security → Microphone`. The recorder uses 16 kHz mono audio, `base.en`, CPU `int8` inference, and energy-based silence detection — a reliable baseline on Apple Silicon.

## World Intelligence

FRIDAY can retrieve live world headlines without an API key:

```text
What's happening around the world?
Give me today's world news.
Open the world monitor.
What are the latest technology headlines?
```

Headlines are aggregated from BBC World, Al Jazeera, NPR World, and Google News RSS. Sources can fail independently — results report which feeds succeeded and include only retrieved headlines. Internet access is required for current news.

The default monitor is `https://worldmonitor.app/`, configurable via `WORLD_MONITOR_URL`, and opens in the system default browser.

- `search_browser` — opens an encoded Google search
- `search_web` — retrieves public Google News RSS results without scraping Google HTML

**Inspect multi-tool orchestration:** Debug logs show tool names and iteration counts without writing conversation or tool payloads to the log.

```bash
DEBUG_TOOLS=true uv run agent_friday.py console
```

The tool-call loop is capped by `MAX_TOOL_ITERATIONS` (default `5`) and supports chained sequences such as `get_world_news` → `open_world_monitor` → final briefing.

## Project Progress

The current MVP supports local Ollama chat, explicit local notes, macOS system and application tools, local Whisper voice input, optional Piper speech output, an MCP server, and RSS-based live news. Recent reliability work validates configuration and model responses, bounds retained conversation history and local file/news reads, adds a local health report, and makes tool failures easier to report safely. Microphone settings can be tuned in `.env`; saved profile data can be inspected or reset with `memory-show` and `memory-clear`.

Suggested next upgrades:

1. Add an automated verification workflow for the existing tool, news, Ollama, and speech tests.
2. Add optional voice activity detection for noisier microphone environments.
3. Add health reporting for model and microphone details without requiring a live microphone session.

The next release should keep local processing as the default and document any feature that requires network access or downloads a model.

## Safety

FRIDAY's tools are read-only or reversible by default:

- No delete-file tool
- No arbitrary shell execution tool
- No automatic software installation
- URLs restricted to HTTP(S) only
- Local notes and profile data are written only when explicitly requested
- URL previews require an exact `FETCH_ALLOWED_HOSTS` entry, reject non-public DNS results, connect to the validated IP, preserve the original hostname for HTTPS verification, do not follow redirects, and read at most 64 KiB of text
- Profile and note files are created with private permissions and written atomically
- RSS feeds use hardened XML parsing

## Configuration

Copy `.env.example` to `.env` to configure Ollama, Whisper, Piper, MCP, URL previews, and the local memory directory. `FETCH_ALLOWED_HOSTS` accepts a comma-separated list of exact hostnames, such as `docs.example.org,news.example.org`; leave it empty to disable URL previews. `FETCH_CONNECT_TIMEOUT` and `FETCH_READ_TIMEOUT` set positive timeout values in seconds (defaults: 3 and 10). Previews accept standard HTTP/HTTPS ports, connect to one validated public IP while retaining the hostname for the `Host` header, TLS SNI, and certificate verification, do not follow redirects, reject compressed response bodies, and return at most 64 KiB of text. This follows OWASP's recommendation to validate the resolved destination and make the HTTP connection use that same address ([SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)); Python's `http.client` supports the underlying HTTP and HTTPS connection behavior ([Python documentation](https://docs.python.org/3/library/http.client.html)).

RSS parsing uses [defusedxml](https://github.com/tiran/defusedxml), which provides hardened wrappers for Python's standard XML parsers. Python's [XML security guidance](https://docs.python.org/3.11/library/xml.html#xml-vulnerabilities) advises care when parsing untrusted XML.

`OLLAMA_KEEP_ALIVE` controls how long the model stays loaded after a request. The default is `5m`; set it to `0` to unload immediately, or use another duration supported by the [Ollama chat API](https://docs.ollama.com/api/chat). `OLLAMA_CONNECT_TIMEOUT` and `OLLAMA_REQUEST_TIMEOUT` tune connection and generation waits in seconds.

`uv run agent_friday.py memory-show` prints the saved profile. `uv run agent_friday.py memory-clear` asks for confirmation before resetting that profile; saved notes are kept. Speech output is opt-in and requires a locally installed Piper executable and model.

> `nomic-embed-text` is intentionally not used in phase 1. Semantic memory can be added later without changing the core provider boundary.

## License

No license has been published yet. All rights are reserved by the author until a license is added.

---

Built by [AnasNihal](https://github.com/AnasNihal) — a privacy-focused local AI agent redesigned to run entirely on your own machine, models, and tools.
