# Ava — Local AI Avatar Assistant + Coding Trainer

A 100%-local personal assistant and coding trainer for a MacBook M3 / 16 GB.
No cloud calls; nothing leaves the Mac. Built per
[local-ai-avatar-assistant-plan.md](local-ai-avatar-assistant-plan.md) (Path A).

## Architecture

```
mic ─▶ Open-LLM-VTuber (Live2D avatar, SenseVoice ASR, Piper TTS)
              │  OpenAI-compatible HTTP
              ▼
       Ava memory proxy :8100  ── injects persona + memory bullets,
              │                   routes text→coder / images→vision
              ▼
          Ollama :11434  (qwen2.5-coder:7b  ⇄  qwen2.5vl:7b, swapped on demand)
```

The `ava` Python package also ships a standalone text CLI (`uv run ava`) with the
same brain, memory, notes/reminders, screen vision, and VS Code text bridge.

## Components

| Piece | Choice | Notes |
|---|---|---|
| Runtime | Ollama (brew service) | models auto-load/unload = the 16 GB swap strategy |
| Coding brain | qwen2.5-coder:7b (~4.7 GB) | default model for chat + `/review` |
| Vision | qwen2.5vl:7b (~6 GB) | loaded on demand for `/look` / screen questions |
| ASR | sherpa-onnx SenseVoice (local) | OLV v1.2.1 doesn't bundle whisper.cpp; this is its supported fully-local default |
| TTS | Piper voice `en_US-amy-medium` via sherpa-onnx | the spec's "Piper", in ONNX form |
| Avatar | Live2D `mao_pro` sample model | personal-use license — don't redistribute |
| Memory | SQLite `data/memory.db` + editable `data/memory.md` | you approve every saved fact |
| Avatar scaffold | Open-LLM-VTuber pinned at **v1.2.1** | `use_mcpp: False` — guidance only, no tools |

## Run

```bash
# Everything (avatar + voice + proxy):
./scripts/start.sh          # then enable Pet Mode in the web UI settings

# Just the text CLI (no avatar):
uv run ava
```

## CLI commands

`/memory` list facts · `/remember <text>` add · `/forget <id>` delete ·
`/import` re-import hand-edited `data/memory.md` · `/notes` · `/reminders` ·
`/look <question>` screenshot → vision model · `/review [path] [question]`
code review from file or clipboard · `/quit`

Natural phrases work too: "make a note: …", "remind me to X in 20 minutes /
at 5pm", "look at my screen …". When Ava learns a durable fact she proposes a
memory bullet; it is saved only if you approve.

## One-time macOS permissions

- **Screen Recording** (System Settings → Privacy) for your terminal — needed by `/look`.
- **Microphone** for the browser when using the voice loop.
- **Notifications** from Script Editor/osascript so reminders pop up.

## Verification status (2026-07-07)

- 33/33 unit tests pass (`uv run pytest`).
- Live: CLI chat, notes, reminders, memory save/list/import, teaching-style
  `/review` (caught a ZeroDivisionError and quizzed instead of solving).
- Live: proxy injects memory (model recites saved facts) and streams SSE.
- Live: OLV → proxy → Ollama → Piper TTS full loop verified over websocket.
- Not yet verified (needs a human at the machine): mic input, pet-mode
  drag-to-corner, screen-capture permission grant, Wi-Fi-off spot check.

## Files

- `ava/` — config, memory, intents, persona, ollama_client, vision, bridge, notify, proxy, cli
- `persona.md` — Ava's editable system prompt (`{MEMORY}` is replaced at runtime)
- `Open-LLM-VTuber/` — pinned scaffold (gitignored); config in `conf.yaml`, voice models in `models/`
- `docs/superpowers/plans/2026-07-07-local-avatar-assistant.md` — implementation plan
