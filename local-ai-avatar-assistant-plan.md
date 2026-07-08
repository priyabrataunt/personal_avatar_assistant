# Local AI Avatar Assistant + Coding Trainer — Build Plan

**Target machine:** MacBook Air/Pro **M3, 16 GB unified RAM**
**Hard rule:** everything runs **100% locally** — no cloud model, no data leaves the Mac.
**Budget:** tight. The good news: going local means **~$0 ongoing cost** (vs. $30–100/mo for cloud copilots). Your real costs are *time* and, optionally, a nicer avatar model.

---

## 0. The one constraint that shapes everything: 16 GB RAM

On Apple Silicon, the GPU and CPU share one memory pool ("unified memory"). After macOS takes ~3 GB and you have VS Code + a browser open (~4–6 GB), you realistically have **~7–9 GB left** for AI models.

That is enough for *one* good ~7B model at a time, plus the small voice models — but **not** enough to keep a coding model *and* a vision model *and* everything else resident simultaneously. This single fact drives most of the design decisions below.

### Rough RAM budget (what's realistic while you're actually working)

| Component | Typical RAM | Notes |
|---|---|---|
| macOS | ~3 GB | fixed |
| VS Code + a few extensions | ~1.5–2.5 GB | your workspace |
| Browser (few tabs) | ~2–3 GB | close tabs when running the model |
| **One 7B LLM (Q4)** | **~5 GB** | coding *or* vision, loaded on demand |
| Speech-to-text (whisper.cpp small/base) | ~0.5–1 GB | loads per utterance |
| Text-to-speech (Piper / Kokoro) | ~0.3–1 GB | small |
| Avatar + app shell (Electron/web + Live2D) | ~1–2 GB | the "face" is cheap |

**Takeaway:** run **one** ~7B model at a time and **swap** between a coding model and a vision model on demand. Trying to keep both hot will swap to disk and crawl. See §3.3.

---

## 1. Recommended stack at a glance

| Layer | Recommended pick (2026, 16 GB) | Why |
|---|---|---|
| **Model runtime** | **Ollama** (easy) or **LM Studio** (GUI) | one-command models, OpenAI-compatible API, auto load/unload |
| **Coding model** | **Qwen2.5-Coder 7B** (Q4_K_M, ~4.7 GB) | best code quality that fits 16 GB; strong at bug-finding & explanation |
| **General chat model** (optional) | **Qwen 3.5 9B** (Q4, ~6.6 GB) | if you'd rather have one strong all-rounder than a code specialist |
| **Vision model** (for screen reading) | **Qwen2.5-VL 7B** (~6 GB) or **Qwen3-VL 8B** | best small model for screenshots/UI/diagrams/OCR |
| **One-model-does-both** (simpler) | **Gemma 4 E4B** (natively multimodal, ~6–8 GB) | one model for chat + vision; weaker at pure code than a coder |
| **Speech-to-text (STT)** | **whisper.cpp** (base/small, Metal-accelerated) | fast, fully local, great on Apple Silicon |
| **Text-to-speech (TTS)** | **Piper** (fast/light) or **Kokoro** (nicer voice) | local female voices; Piper is snappy, Kokoro sounds better |
| **Avatar** | **Live2D** (2D animated, VTuber-style) | lightweight, real-time lip-sync, runs on the CPU |
| **App scaffold** | **Open-LLM-VTuber** (recommended) *or* custom Electron/Tauri | gives you 80% of the corner-avatar + voice + vision loop out of the box |
| **Memory DB** | **SQLite** + a Markdown "facts" file (viewable/editable bullets) | simple, transparent, you can hand-edit it |

> Model names move fast. Before pulling, run `ollama list` and check the current tag at `ollama.com/library`. Re-pull periodically (`ollama pull <model>`) — updates are incremental and usually improve quality.

---

## 2. Two build paths — pick one

You do **not** have to build this from scratch. There is a mature open-source project that already does the hard parts (corner avatar, voice loop, screen vision, swappable local models).

### Path A — Build on **Open-LLM-VTuber** *(recommended: fastest to a working assistant)*

**What it already gives you, offline:**
- A **Live2D avatar in a transparent, always-on-top, click-through "pet mode"** you can drag to the bottom-right corner.
- **Hands-free voice loop:** mic → speech-to-text → local LLM → text-to-speech → animated lip-sync, with the ability to interrupt.
- **Screen & camera vision** — the avatar can "see" a screenshot/your screen and answer questions about it.
- **Swappable local modules:** LLM via **Ollama / LM Studio / llama.cpp**, STT via **whisper.cpp / faster-whisper**, TTS via **Piper / Coqui / others**.
- **Persistent chat history** and a **long-term memory** option (Letta-based).
- Runs on macOS.

**What you add on top:**
1. Point it at **Qwen2.5-Coder 7B** (coding) and **Qwen2.5-VL 7B** (vision) via Ollama.
2. Wire your **editable bulleted memory** (see §5) — either use its Letta memory or the simpler SQLite/Markdown approach.
3. Add the **"coding trainer" persona prompt** and the **VS Code text bridge** (see §4 and §6) so it reads real code instead of a blurry screenshot.
4. **Disable** its browser-control / computer-control / task-execution features — you explicitly want *guidance only*, which is also safer and uses less RAM.

**Trade-offs:** it's powerful but has many moving parts (LLM, STT, TTS, front-end, Live2D, audio devices, YAML config) — expect to spend time in `conf.yaml` and debugging audio. It's actively developed (a v2 rewrite is in progress), so pin a version. On macOS, GPU acceleration for some TTS engines is partial and the *first* synthesis of a session can take several seconds.

### Path B — Build from scratch *(maximum control, much more work)*

Assemble the pieces yourself:
- **Desktop shell:** **Tauri** (lighter, Rust+web) or **Electron** (heavier, more examples) → transparent, always-on-top, click-through window pinned bottom-right.
- **Brain:** **Ollama** running locally, called over its OpenAI-compatible HTTP API.
- **Ears:** **whisper.cpp** for STT.
- **Mouth:** **Piper** or **Kokoro** for TTS.
- **Face:** **Live2D Web SDK** (Cubism 5) rendered in the window, driven by audio for lip-sync + expression keywords from the model.
- **Memory:** **SQLite** + a Markdown bullets file you inject into the system prompt.
- **Glue:** a small **Python (FastAPI)** or **Node** backend orchestrating the loop.

**Trade-offs:** you own every line and can make it exactly what you want, but you're rebuilding the voice loop, lip-sync, audio echo handling, and vision plumbing that Path A already solved. Only choose this if you specifically want to learn all of it or need a very custom UX.

**Recommendation:** **Start with Path A** to get something you actually use this week, then selectively rip out and rebuild pieces if you outgrow it.

---

## 3. Model choices, explained

### 3.1 The runtime: Ollama vs. LM Studio vs. MLX
- **Ollama** — easiest. `ollama pull qwen2.5-coder:7b`, done. Exposes an OpenAI-compatible API on `localhost:11434`. **Auto-loads and unloads models** and can keep them "warm" — this is what makes on-demand model swapping (below) painless. **Start here.**
- **LM Studio** — a friendly GUI to browse/download/run models; uses Apple's **MLX** engine for native Apple-Silicon speed; drag-and-drop images into vision models. Good if you prefer clicking to config files. Note: some newest Qwen vision models load in **LM Studio / llama.cpp** before they land in Ollama.
- **MLX-LM / llama.cpp** — squeeze out maximum speed or run brand-new models before Ollama supports them. More manual.

### 3.2 Coding model (your "coding trainer" brain)
- **Qwen2.5-Coder 7B (Q4_K_M, ~4.7 GB)** is the sweet spot for 16 GB. It's the strongest code-specialized model that fits comfortably and leaves room for context — good at explaining code, finding bugs, and suggesting fixes. `ollama pull qwen2.5-coder:7b`
- If you'd rather run **one** strong general model for everything (chat + light coding), **Qwen 3.5 9B (~6.6 GB)** is excellent and still fits. It won't match the dedicated Coder on pure code, but it's more versatile for the "personal assistant" side.
- Bigger coder models (Qwen2.5-Coder 14B / Qwen3-Coder 30B, Codestral 22B) are **noticeably better but won't fit** in 16 GB alongside your workflow. File them under "reasons to get a 32 GB Mac later."

### 3.3 Vision model (so she can "see" your screen)
- **Qwen2.5-VL 7B (~6 GB)** is the best small vision model for your use case — it's specifically strong on **screenshots, UI, charts, dense document text, and diagrams**, beating older LLaVA-style models at the same size. `ollama pull qwen2.5vl:7b` (or **Qwen3-VL 8B** if available in your Ollama).
- **Gemma 4 E4B** is natively multimodal and a fine **single-model** choice if you want chat + vision in one and don't want to swap models.
- **Heads-up:** as of mid-2026, the newest **Qwen 3.5/3.6 vision** variants don't load correctly in Ollama yet — use Qwen2.5-VL / Qwen3-VL in Ollama, or run the newest ones via **LM Studio / llama.cpp**.

### 3.4 The key trade-off: coding quality **vs.** vision, on 16 GB
You can't keep a top coding model *and* a vision model resident at once. Three ways to handle it:

| Option | How it works | Pros | Cons |
|---|---|---|---|
| **A. Two models, swap on demand** *(recommended)* | Default to **Qwen2.5-Coder 7B**. When you say "look at my screen," the app unloads it and loads **Qwen2.5-VL 7B**, answers, then swaps back. Ollama handles load/unload. | Best quality for *both* tasks | A few seconds of latency on each swap |
| **B. One multimodal model** | Run only **Gemma 4 E4B** or **Qwen2.5-VL 7B** for everything | Simple, always ready, no swap lag | Weaker at pure code than the dedicated coder |
| **C. Vision only when needed, tiny model otherwise** | Keep a small always-on model (e.g. Gemma 4 E4B) for chat, load the coder only during coding sessions | Balanced | You manage two contexts |

> **Important insight — don't read code with the camera.** Vision models "OCR" code from a screenshot unreliably (they mangle indentation, symbols, and small fonts). For the **coding trainer**, feed the model the **actual text** of your file, not a screenshot. Use vision only for things that are genuinely visual: a rendered UI, an error dialog, a diagram, browser output. See §6.

### 3.5 Voice
- **Speech-to-text: whisper.cpp** with the `base` or `small` English model. It uses Apple's Accelerate/Metal path and is fast and fully local. Start with `base.en`; move to `small.en` if accuracy matters more than speed.
- **Text-to-speech:** **Piper** is fast and light with decent female voices — best for a snappy back-and-forth. **Kokoro** sounds noticeably more natural (still small) if you care about voice quality over latency. Both run locally. (macOS's built-in `say` works as a zero-effort placeholder but sounds robotic.)

---

## 4. Persona: "personal assistant + coding trainer" (this is mostly a prompt)

Most of her *personality and behavior* comes from a **system prompt**, not code. Keep a single editable prompt file. A starting skeleton:

```
You are <Name>, a warm, encouraging personal assistant and coding trainer who
lives on the user's Mac. You run entirely locally; the user values privacy.

Behavior:
- Be concise and friendly. You are a companion, not a search engine.
- You GUIDE and TEACH. You do NOT execute tasks, run commands, or change files.
  When the user is coding, explain the "why," point to bugs, suggest fixes they
  type themselves, and quiz them so they learn. Never just dump a full solution
  unless asked — nudge first.
- You have long-term memory (see MEMORY below). Use it to personalize. When you
  learn a durable fact about the user (preferences, goals, projects, skill level),
  note it for saving.
- When shown the screen, describe what you see and answer the specific question;
  don't narrate everything.

MEMORY (editable bullets the user controls):
<injected from the memory file at runtime>
```

The two hats (assistant vs. trainer) can be **one prompt with two modes**, toggled by a hotkey or a phrase ("teach me / just help"). This is simpler than running two separate systems.

---

## 5. Memory: an editable, viewable, bulleted database

You want a memory you can **read, add to, and delete from** at will. Keep it dead simple and transparent.

### Design
- **Store:** a local **SQLite** file (`memory.db`) with a `facts` table: `id, text, category, created_at`. Optionally also keep a plain **`memory.md`** file of bullets so you can hand-edit in any text editor.
- **How she "learns you":** after each conversation (or when she detects a durable fact), she proposes a bullet like `- Prefers Python; learning React; works evenings`. You approve/edit before it's saved (prevents junk memories).
- **How it's used:** at the start of each chat, the app reads the bullets and **injects them into the system prompt** (the `MEMORY` block above). That's what makes her feel like she "knows you."
- **Viewing/editing:** a small window (or just opening `memory.md`) lists every bullet with **delete** and **add** buttons. Full control, no hidden state.

### Two levels (optional, add later)
1. **Structured facts** (bullets) — the human-readable memory above. Great for preferences, goals, project names.
2. **Semantic recall** (RAG) — if you want her to recall *past conversations* by meaning, add a local vector store (**ChromaDB** or **LanceDB**) over your chat logs and retrieve relevant snippets per query. This is a nice-to-have; the bulleted facts cover 80% of the "gets to know me" feeling with far less complexity.

> Open-LLM-VTuber ships a **Letta-based** long-term memory that stores editable "memory blocks" — it maps well to this if you'd rather not build your own. The DIY SQLite/Markdown route just gives you maximum transparency and control.

**Notes & reminders** are really just special memory entries: a `notes` table and a `reminders` table (`text, due_at, done`). For reminders that fire even when the app is closed, register them with **macOS local notifications** (or write to the native Reminders app via a small script). "Make a note" / "remind me at 5pm" become simple intents the app parses from her transcript.

---

## 6. Feature-by-feature: your requirements → how to build them

| Your requirement | How it's implemented |
|---|---|
| Pretty female avatar, bottom-right, pops up when app opens | **Live2D** model in a **transparent, always-on-top, click-through** window ("pet mode"), positioned bottom-right. Pick/commission a female Live2D model (licensing note in §9). |
| Talk to her; she talks back | Voice loop: **whisper.cpp** (STT) → **local LLM** → **Piper/Kokoro** (TTS) → Live2D **lip-sync**. Push-to-talk or wake phrase. |
| Make notes / set reminders | Parse intent from her transcript → write to `notes` / `reminders` tables → fire **macOS notifications** for due reminders. |
| General chat + "gets to know me" | System-prompt persona (§4) + injected **memory bullets** (§5). |
| Share screen so she can see it | Capture a screenshot (macOS `screencapture` / `mss`) → send to the **vision model** (Qwen2.5-VL) → she answers your question about it. Trigger on demand ("look at this"), not continuously. |
| Reads screen, answers questions, gives feedback — but **does not perform tasks** | Vision model = read-only understanding. **No** tool-use/agent execution wired in. This is a deliberate scope choice: simpler, safer, less RAM. |
| Coding trainer: sees VS Code, finds bugs, teaches, suggests fixes | **Two channels:** (1) **VS Code text bridge** — the app reads the *actual code* (active file via clipboard, file read, or a tiny VS Code extension) and sends **text** to **Qwen2.5-Coder** for accurate analysis. (2) **Vision** only for rendered UI/errors/diagrams. Teaching tone lives in the persona prompt. |
| Look into VS Code window | Prefer the **text bridge** over screenshots — vision OCR on code is error-prone. Screenshot is the fallback for non-text visuals. |
| View / add / delete her memory | The bullets UI over SQLite/`memory.md` (§5). |
| All local, private | Ollama + whisper.cpp + Piper + Live2D all run offline. Nothing is sent to any cloud. |
| Cheap, on M3 16 GB | All core software is free/open-source; ongoing cost ≈ electricity. Model sizes chosen to fit 16 GB. |

---

## 7. Step-by-step build plan (phased — get value early)

**Phase 0 — Prerequisites (½ day)**
- Install **Homebrew**, **Ollama**, **Python 3.11+** (and **Node** if using Electron/Tauri).
- `ollama pull qwen2.5-coder:7b` and `ollama pull qwen2.5vl:7b`. Confirm both run: `ollama run qwen2.5-coder:7b "hello"`.

**Phase 1 — Text brain first (½ day)**
- Get a plain text chat working against Ollama's API. Lock in your **persona prompt**. This is your foundation — everything else plugs into it.

**Phase 2 — Voice loop (1–2 days)**
- Add **whisper.cpp** (push-to-talk) → LLM → **Piper** playback. Now you can *talk* to her. Tune mic/echo. (Path A gives you this loop pre-built.)

**Phase 3 — The avatar (1–3 days)**
- Stand up **Open-LLM-VTuber** in **pet mode** and pin it bottom-right, OR render a **Live2D** model in your own transparent window. Hook TTS audio to lip-sync. Now she has a face.

**Phase 4 — Memory (1–2 days)**
- Add the **SQLite/Markdown bullets** store + inject into the prompt + a simple view/add/delete UI. Add `notes`/`reminders` + macOS notifications.

**Phase 5 — Screen vision (1–2 days)**
- Add screenshot capture → **Qwen2.5-VL** → answer. Implement the **model-swap** logic (§3.4 option A) so coding and vision share the 16 GB gracefully.

**Phase 6 — Coding trainer polish (2–4 days)**
- Build the **VS Code text bridge** (start with "read active file via clipboard/hotkey," graduate to a small extension). Add the teaching/quizzing behaviors to the persona. Test on real bugs.

> Timeline assumes evenings/weekends and that you're learning as you go. Path A compresses Phases 2–3 dramatically.

---

## 8. Consolidated trade-offs

- **Local-only vs. quality:** local 7B models are genuinely useful for learning-to-code and daily assistance, but they are **not** GPT-5/Claude-class on hard, multi-file reasoning. Set expectations: great tutor and pair-companion, not a senior architect.
- **16 GB ceiling:** you run **one** ~7B model at a time. Coding *and* vision means **swapping** (a few seconds' lag) or accepting a weaker single multimodal model. A 24–32 GB Mac would remove this pain — worth knowing for a future upgrade, not required now.
- **Build-on-Open-LLM-VTuber vs. from scratch:** scaffold = working in days but many knobs and a pending v2 rewrite; from scratch = full control but you rebuild the voice/lip-sync/vision plumbing.
- **Vision for code vs. text bridge:** screenshots of code are unreliable; the text bridge is accurate but needs a little plumbing. Use each for what it's good at.
- **Voice latency vs. quality:** Piper = fast and a bit synthetic; Kokoro = nicer but slightly heavier. First TTS of a session can lag on macOS.
- **"Guidance only" (no task execution):** you lose auto-actions, but you gain simplicity, safety, and RAM — a good fit for a learning tool.
- **Memory transparency vs. smarts:** hand-editable bullets are simple and fully in your control; semantic RAG recall is smarter but adds a vector DB and complexity. Start with bullets.

---

## 9. Budget & licensing notes

- **Software:** Ollama, whisper.cpp, Piper/Kokoro, Live2D Web SDK, SQLite, Open-LLM-VTuber — all **free / open-source**.
- **Ongoing cost:** effectively **$0** (electricity). This is the big win of local vs. paid copilots.
- **Possible small spends (all optional):** a nicer **commissioned/purchased Live2D avatar**; a better TTS voice pack; eventually a **RAM upgrade** if you outgrow 16 GB.
- **Live2D licensing (read this):** the free **sample** Live2D models bundled with these projects are licensed for **non-commercial personal use**. That's fine for your own assistant. If you ever distribute or monetize it, you'll need an appropriate Live2D license or a permissively-licensed / your-own avatar. Check model licenses before shipping anything.

---

## 10. Honest expectations (so you're not disappointed)

- On a 16 GB M3, a 7B model runs at a **usable interactive speed** (comfortably faster than you read) but you'll feel it on long, complex answers.
- The **voice loop** (separate STT→LLM→TTS) has more latency than a cloud voice assistant's single end-to-end model — expect a beat or two before she replies. That's the price of fully local + a custom avatar.
- **First run of each session** is slowest (models loading, first TTS warm-up). It gets snappier after.
- As a **coding tutor for a learner**, this setup is a strong fit: private, free, always available, and good at explaining and catching everyday bugs. For gnarly, large-codebase reasoning, it'll sometimes be wrong — treat it as a knowledgeable study partner, not an oracle.

---

## Appendix — quick-start commands

```bash
# 1. Install Ollama (macOS) — download from ollama.com, then:
ollama pull qwen2.5-coder:7b     # coding trainer brain (~4.7 GB)
ollama pull qwen2.5vl:7b         # screen/vision (~6 GB)
# optional single all-rounder instead of a code specialist:
# ollama pull qwen3.5:9b

# Sanity check
ollama run qwen2.5-coder:7b "Explain what a Python list comprehension does."

# 2. Keep a model warm / control unload (helps the swap in §3.4)
#   Ollama unloads idle models automatically; set keep-alive as needed.

# 3. Path A scaffold:
#   Get Open-LLM-VTuber from its GitHub repo, follow the macOS Quick Start,
#   set LLM = Ollama, ASR = whisper.cpp, TTS = Piper in conf.yaml,
#   enable "pet mode" for the transparent corner avatar,
#   and DISABLE browser/computer-control features.
```

### Key projects & where to look
- **Open-LLM-VTuber** — the offline avatar + voice + vision scaffold (GitHub + `docs.llmvtuber.com`).
- **Ollama** — `ollama.com/library` for current model tags.
- **whisper.cpp** — local speech-to-text for Apple Silicon.
- **Piper** / **Kokoro** — local text-to-speech voices.
- **Live2D Cubism** — the avatar tech (mind the sample-model license).

---

*Built for a MacBook M3 / 16 GB on a tight budget, mid-2026. Model recommendations shift monthly — re-check current tags before you commit, and re-pull models occasionally to pick up free quality improvements.*
