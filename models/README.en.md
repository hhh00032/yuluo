# Model directory

[简体中文](README.md) ｜ English

Model weights are large and are not tracked by Git (see the root `.gitignore`). You need to place them in your local model directory.

YuLuo v1.0.0 uses **SenseVoice-Small** (ONNX export) for local recognition and expects these three files under `models/SenseVoice-Small/`:

| File | Size (local copy) | Purpose |
| --- | --- | --- |
| `SenseVoice-Encoder.fp16.onnx` | about 447 MB | Encoder |
| `SenseVoice-CTC.fp16.onnx` | about 25.7 MB | CTC decoder head |
| `tokenizer.bpe.model` | about 377 KB | SentencePiece tokenizer |

## Origin and license

These files are ONNX-format derivatives of **SenseVoiceSmall**. They are not committed or uploaded by this repository. The model is published by FunAudioLLM / FunASR (Alibaba Group), **not under this project's MIT license**, and carries its own model license.

- Original model: [FunAudioLLM/SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)
- License and full text (bundled copy): [licenses/SenseVoiceSmall-MODEL_LICENSE.md](../licenses/SenseVoiceSmall-MODEL_LICENSE.md)
- Upstream note: [QwenAudio/SenseVoice · MODEL_LICENSE.md](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)

Under the license version reviewed on 2026-12-28 (FunASR Model Open Source License v1.1 with the SenseVoiceSmall addendum), you may run, modify, convert and redistribute the original or derivative weights (ONNX and INT8 are explicitly covered), use them commercially, and ship them with an app. You do not have to disclose your application source code. When distributing an app that includes the model, keep the attribution “SenseVoiceSmall by FunAudioLLM / FunASR, Alibaba Group”, link to the original model and license, and include the full license text. For the complete component list, see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) at the repository root (written in Chinese).

## Paths

- From source (`python -m yuluo`): reads `<repo>/models/SenseVoice-Small/` by default.
- Packaged app (`dist/YuLuo/YuLuo.exe`): reads `models/SenseVoice-Small/` next to the executable. `scripts/build.ps1` copies the models to `dist/YuLuo/models/` while building.
- You can also point elsewhere with `--models-dir` or the `YULUO_MODELS_DIR` environment variable.

If any of the three files is missing, the interface shows an engine error naming the missing files. History and settings are unaffected.
