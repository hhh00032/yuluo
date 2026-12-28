<div align="center">
  <img src="assets/app_icon_256.png" width="92" alt="YuLuo app icon">
  <h1>YuLuo · 语落</h1>
  <p><strong>Hold to speak. Release to type.</strong><br>
  A quiet, local-first, single-process dictation app for Windows.</p>
  <p><a href="README.md">简体中文</a> ｜ English</p>
  <p>
    <img alt="Platform: Windows 10/11 x64" src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-111111?style=flat-square">
    <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-333333?style=flat-square">
    <img alt="Interface: Chinese and English" src="https://img.shields.io/badge/UI-English%20%2F%20%E4%B8%AD%E6%96%87-444444?style=flat-square">
    <img alt="Local ONNX inference" src="https://img.shields.io/badge/Inference-Local%20ONNX-222222?style=flat-square">
    <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-555555?style=flat-square">
  </p>
</div>

![YuLuo voice settings in English, white appearance](docs/images/en/settings.png)

<p align="center"><sub>English interface · White appearance. Captured from the offscreen smoke test; history entries, custom keys and recordings are sample data.</sub></p>

YuLuo folds the speech-recognition service and the typing client into a single desktop app. Hold the wake key while chatting, writing or taking notes, then release. The words appear right at your cursor, transcribed on your PC — no window switching, no browser tab, no account.

## Why YuLuo

- **One process, one tray icon.** Interface, audio, recognition and text output live in one program. There is no local WebSocket port and no hidden recognizer child process. When you quit, nothing is left running.
- **Hold to speak, release to type.** Mouse X2 (the thumb side button) is the default wake key. Caps Lock, Right Alt, F2 or your own keyboard/mouse keys work too. A mouse wake key is captured completely: a quick tap only cancels, with no extra click or back/forward event — so it cannot hit whatever sits under your cursor.
- **Local recognition, no network.** An on-device ONNX build of SenseVoice-Small transcribes when you release the key. Choose auto-detect, Chinese, English, Japanese, Korean or Cantonese. Your voice never leaves the computer.
- **Your names, your spelling.** The hotword library corrects commonly misheard words — teach it `语落` and it can turn the near-homophone `雨落` back into the right name. Replacement rules pin exact spellings, such as `毫安时 = mAh` or `赫兹 = Hz`. Both only affect later dictation and never rewrite saved history.
- **History that stays, and your voice when you want it.** Text history keeps the latest 200 entries; copy, retype or expand long passages. Optional WAV recordings are kept separately, can be played or stopped right in history, and their folder opens from settings.
- **Chinese / English interface, on demand.** Switch between the Chinese and English interfaces at any time; the change is immediate. Recognition language is a separate setting, so there is nothing to reinstall.
- **White / Black — two quiet appearances.** White is the default; Black uses near-black ground, charcoal cards and softly lifted text. History, buttons, floating status and icons all follow. Warm orange is reserved for *actually listening* and returns to neutral monochrome afterwards.

## Gallery

Chinese interface, white appearance. History entries, custom keys and recordings shown below are sample data.

| Listening | Dictation history |
| --- | --- |
| ![Listening: the top bar and status pill turn warm orange](docs/images/listening.png) | ![Dictation history: text and recording timeline](docs/images/history.png) |
| **Words & rules** | **About YuLuo** |
| ![Words & rules: compact aligned syntax hints and examples](docs/images/hotwords.png) | ![About YuLuo: local files and credits](docs/images/about.png) |

<details>
<summary>Black appearance preview</summary>
<p align="center">
  <img src="docs/images/dark.png" width="49%" alt="Chinese interface, voice settings in black appearance">
  <img src="docs/images/dark-listening.png" width="49%" alt="Chinese interface, listening in black appearance">
</p>
</details>

The English interface is shown at the top of this README. For the original-language documentation with the same information, see [简体中文](README.md).

## Quick start

Current version: **v1.0.0**. Download the portable Windows x64 build (ZIP, ready to run) from [GitHub Releases](https://github.com/hhh00032/yuluo/releases/latest), or run it from source / build it locally.

```powershell
# After extracting the downloaded ZIP, from the extraction folder
.\YuLuo\YuLuo.exe

# Or after building locally from the source repository
.\dist\YuLuo\YuLuo.exe
```

The first launch takes roughly 2–4 seconds to load the model in the background. Once the tray icon is available and the top-right pill says **Ready** and the slim bar says **Hold to speak**, you are set.

1. Put the caret where the text should go — a chat box, editor or note.
2. **Hold Mouse X2 and speak, then release.** A tap shorter than about 0.3 seconds, or a silent take, is ignored.
3. When recognition finishes, the text is typed at the caret. If focus is inside YuLuo, it returns to the previous external window first.
4. If automatic typing fails, the text is still the newest entry in **Dictation history** — use **Copy** or **Retype**.

Right-click the tray icon for **Open YuLuo / Pause dictation / Retype latest result / Quit YuLuo**. While paused, the wake key behaves normally again. To leave nothing running in the background, use **Quit YuLuo** from the tray menu.

## Usage

### Wake key

Open **Voice settings → Wake key**.

- The first row holds the presets **Caps Lock / Right Alt / F2**. One click selects one.
- After **Custom:** come your saved custom keys. The default **Mouse X2** is the first one. Click **+** at the end to start capture (the plus turns high-contrast and the key chips dim), then press the keyboard or mouse button you want. Right click, middle click, X1 and X2 are supported; left click or Esc cancels capture.
- A new key becomes a new chip before **+** and activates immediately. Capturing a key that already exists does not duplicate it; it just selects it. Only one wake key is active at a time, shown with inverted contrast.
- To remove a custom key, hover over its chip for about half a second; a small × appears at the lower-right corner. Clicking it removes only that key. No × appears while capturing.
- A mouse button selected as the wake key is fully intercepted: press and release only control dictation. Unselected buttons and the left mouse button behave normally. Pausing, quitting or switching wake keys restores the old button to the system immediately.

### Recognition, output and dictation habits

- **Recognition language**: auto-detect, or pick Chinese, English, Japanese, Korean or Cantonese. It is independent of the interface language.
- **Output**: **Type directly** simulates typing at the caret. If an app refuses simulated keystrokes, switch to **Paste from clipboard**. Failed text is still available to copy or retype from history.
- **Trim trailing punctuation**: removes extra commas and periods at the end of each result; punctuation inside the sentence is untouched.
- **Save dictation notes**: writes a daily Markdown journal on this PC (on by default). It is separate from dictation history, which always keeps the latest 200 text entries.
- **Save recordings too**: off by default. When on, new dictations are also saved as WAV; text is unaffected, and turning it off does not delete existing WAVs.
- **Show floating dictation status**: off by default. Typed text is already feedback; when enabled, a small overlay at the bottom shows listening, recognizing and result states.

### Words & rules

Both editors live on **Words & rules**. Save each one independently; changes apply from the next phrase. Lines starting with `#` are comments and take no part in recognition or replacement.

**Hotword library** takes one word per line. Separate spellings or sounds for the same thing with `|`:

```text
语落
CapsWriter
阿尼亚 | 阿尼亚
# Notes
```

Hotword correction focuses on Chinese pinyin near-homophones — good for names, brands and recurring jargon. It improves the odds but does not guarantee every match. For English capitalization, units and exact formats, use replacement rules instead.

**Replacement rules** take one `find = replace` per line, with one space on each side of `=`:

```text
毫安时 = mAh
赫兹 = Hz
语落\s*语音 = 语落语音
# Notes
```

The left side is usually ordinary text, but can be a regular expression to describe a class of spellings. Rules run from top to bottom, and a match is always replaced.

### Language, appearance, history and recordings

- **Language & appearance** sits at the top of **Voice settings**, between the slim **Hold to speak** bar and **Wake key**. Pick the interface language (简体中文 / English) and background (**White** / **Black**) independently; both apply immediately and save automatically. Interface language, background and recognition language are three separate choices.
- In dictation history, an entry with both text and a recording offers **Play**; a recording with no text shows **Audio only · duration**. While playing, that row switches to **Stop**; only one entry plays at a time. Switching pages or starting another dictation stops playback. A missing or damaged file only reports that it cannot play; the text is untouched.
- Recordings are stored locally as `audio\YYYYMMDD-HHmmss-ffffff.wav`, 16 kHz mono PCM WAV. You can also click **Open recordings folder** on the **Save recordings too** row in **Voice settings**.
- Long text in history is collapsed by default; use **Show all** / **Show less**. Text that was not typed automatically is marked. Cleaning up or expiring text history does not delete recordings saved separately.

## Where your data lives

YuLuo is portable: settings, notes, logs, recordings and models stay beside the program. Nothing is written to the registry, AppData or the network.

| What | Portable build (`dist\YuLuo\`) | Running from source (repo root) |
| --- | --- | --- |
| Settings & preferences | `data\config.json` | `.runtime\config.json` |
| Daily dictation notes | `data\records\YYYY-MM-DD.md` | `.runtime\records\YYYY-MM-DD.md` |
| Optional recordings | `data\audio\*.wav` | `.runtime\audio\*.wav` |
| Runtime log | `data\logs\yuluo.log` | `.runtime\logs\yuluo.log` |
| Speech model | `models\SenseVoice-Small\` | `models\SenseVoice-Small\` |

Interface language (`ui_language`) and background (`theme`) live in `config.json` as well. Use `--data-dir` / `--models-dir` or `YULUO_DATA_DIR` / `YULUO_MODELS_DIR` to point them elsewhere; `--hidden` starts in the tray only, and `--version` prints the version. The whole `dist\YuLuo` folder can be copied to another disk.

## Run from source

**Requirements**: Windows 10/11 x64, Python 3.12 (developed and verified on 3.12.16), a working microphone in a desktop session, and [uv](https://docs.astral.sh/uv/). The commands below keep the virtual environment, caches and temporary files inside the repository rather than writing to your C: user profile.

```powershell
$repo = "D:\path\to\my-first-repo"  # use your checkout path
Set-Location -LiteralPath $repo
$env:UV_CACHE_DIR = "$repo\.cache\uv"
$env:TEMP = "$repo\.tmp"; $env:TMP = "$repo\.tmp"; $env:PIP_CACHE_DIR = "$repo\.cache\pip"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$repo\src"

# Runtime, test and build dependencies go into the repo-local .venv
uv sync --extra dev --extra build

# Start YuLuo
& "$repo\.venv\Scripts\python.exe" -m yuluo
```

**Model weights are not distributed through Git.** After cloning, follow [models/README.en.md](models/README.en.md) to place three files in `models\SenseVoice-Small\`: the encoder (~447 MB), CTC head (~25.7 MB) and tokenizer (~377 KB).

### Tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
$env:TEMP = "$repo\.tmp"; $env:TMP = "$repo\.tmp"
$env:PYTHONDONTWRITEBYTECODE = "1"
& "$repo\.venv\Scripts\python.exe" -m pytest -q --basetemp "$repo\.tmp\pytest-tmp" -o cache_dir="$repo\.cache\pytest"
```

There are **124 automated tests** covering configuration validation and legacy migration, custom wake-key capture/switching/hover removal and mouse interception, audio capture, SenseVoice inference, pinyin hotwords, regex replacement, output target protection, persistence and merging of history/notes/separate recordings, WAV playback, instant bilingual and dual-theme switching, all four pages, HUD colors and real text contrast, and more. `QT_QPA_PLATFORM=offscreen` is only for headless tests; a real run uses the Windows platform plugin.

### Repackage

```powershell
powershell -ExecutionPolicy Bypass -File "$repo\scripts\build.ps1"
```

The script keeps icon generation, PyInstaller configuration, caches and temporary files inside the repository. It builds a onedir app at `dist\YuLuo\` (no extraction to a C: temp directory at runtime) and copies models, upstream license texts and third-party notices beside it. The output is about 640 MB including roughly 452 MB of model weights. `models/`, `.venv/`, `dist/` and caches are ignored by Git.

## Project layout

```text
yuluo/
├─ src/yuluo/
│  ├─ app.py              # CLI flags, single instance, QApplication startup and clean shutdown
│  ├─ controller.py       # wake → record → recognize → post-process → type → save
│  ├─ audio.py            # microphone capture (16 kHz mono), ring buffer and levels
│  ├─ trigger.py          # global mouse/keyboard wake, press/release, short-tap cancel
│  ├─ trigger_spec.py     # presets and custom keyboard/mouse identifiers, labels, validation
│  ├─ engine_thread.py    # background recognizer thread inside the same process
│  ├─ output.py           # typing / clipboard paste and target-window protection
│  ├─ recordings.py       # separate recording scan, durations and history timeline
│  ├─ playback.py         # single-track WAV playback, system backend and cleanup
│  ├─ i18n.py             # Chinese / English interface copy
│  ├─ config.py / paths.py / postprocess.py / logging_setup.py
│  ├─ inference/          # SenseVoice ONNX inference (encoder + CTC + tokenizer)
│  ├─ hotword/            # pinyin hotword correction and regex rules (CapsWriter components)
│  └─ ui/                 # bilingual, dual-theme UI, widgets, window, tray HUD, app icon
├─ assets/                # app_icon.svg and generated ico/png
├─ models/                # local weights are not committed; instructions only
├─ packaging/             # YuLuo.spec, PyInstaller entry point
├─ scripts/               # make_icon.py, build.ps1
├─ tests/                 # automated pytest suite
├─ docs/images/           # real screenshots of the Chinese and English interfaces
├─ licenses/              # upstream, model and bundled-runtime license texts + Qt SPDX list
├─ LICENSE, THIRD_PARTY_NOTICES.md, README.md, README.en.md, pyproject.toml
└─ dist/YuLuo/            # local build output (ignored, never pushed)
```

## Scope and known limits

- **Dictation only**: no LLM rewriting, remote server/multi-device client, alternative ASR engine or word-by-word streaming. SenseVoice recognizes after you release the wake key.
- **Hotwords are mainly for Chinese near-homophones**: exact English casing, units and formats belong in replacement rules. More hotwords add matching time roughly linearly, so keep the list to names you actually use.
- **A global wake key is a system-wide listener**: while YuLuo is running it listens for the selected mouse or keyboard key; pausing dictation or quitting restores normal behavior at once.
- **No code signing or installer yet**: this is a portable onedir build. If SmartScreen warns on another PC, it is the usual unsigned-app prompt — decide for yourself whether you trust it.
- **Typing compatibility varies**: a few elevated apps or unusual input boxes may reject simulated keystrokes. Use **Paste from clipboard** or copy from history instead.
- **Platform**: Windows 10/11 x64 only.

## License & credits

- **YuLuo's original code** is released under the **MIT License** — see [LICENSE](LICENSE). The entry point, interface, audio capture, global wake, text output, recording playback and packaging scripts were written for this project.
- **CapsWriter-Offline**: the recognition engine interface, pinyin hotword components (`PhonemeCorrector`, `FastRAG`, etc.) and regular-expression replacement (`RuleCorrector`) are adapted or reused from [HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline), Copyright (c) 2026 Haujet Zhao, under the MIT License. YuLuo is an independent project and not an official distribution of CapsWriter-Offline. Source files keep attribution comments; the upstream MIT text is in [licenses/CapsWriter-Offline-LICENSE.txt](licenses/CapsWriter-Offline-LICENSE.txt).
- **SenseVoiceSmall** is published by FunAudioLLM / FunASR (Alibaba Group). The **model weights are not under this project's MIT license**; they carry their own [model license](licenses/SenseVoiceSmall-MODEL_LICENSE.md), which permits use, modification, conversion and redistribution of derived weights such as ONNX/INT8 (including inside an app), and commercial use, provided the model name, attribution and license are kept. This repository does not commit the weights; it only documents how to populate the local ONNX copy, see [models/README.en.md](models/README.en.md).
- The desktop interface uses **PySide6** and global mouse/keyboard wake uses **pynput**, both LGPL-3.0. The app icon is original to this project. Other bundled components are under MIT, BSD, Apache-2.0 and similar licenses. The full component list, purposes and distribution notes are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) (written in Chinese; original license texts are in English). Original texts live in `licenses/` and are copied into `dist\YuLuo\licenses\` during packaging.

---

<p align="center"><sub>YuLuo · 语落 — Hold to speak. Release to type.</sub></p>
