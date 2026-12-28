# 语落（YuLuo）第三方组件、许可与来源说明

> 核查基准：v1.0.0，2026-12-28。本文件是工程侧的组件清单与许可归档，不构成法律意见。
> 仓库内的 `licenses/` 保存了对应许可原文、上游声明和 Qt SPDX 清单；打包时随程序一并复制。

## 1. 项目自身与 CapsWriter-Offline

- 语落原本的入口、界面、音频采集、全局唤醒、文字输出、录音回放与打包脚本由本项目作者编写，以 **MIT License** 发布。版权与完整许可见根目录 [LICENSE](LICENSE)。
- 识别引擎适配、音素热词纠错（`PhonemeCorrector`、`FastRAG` 等）与正则替换（`RuleCorrector`）组件改写/复用了 [HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline) 的 MIT 代码；对应源码文件保留了来源注释。
- CapsWriter-Offline 原项目：Copyright (c) 2026 Haujet Zhao，MIT License。原文副本见 [licenses/CapsWriter-Offline-LICENSE.txt](licenses/CapsWriter-Offline-LICENSE.txt)。语落是独立项目，不是它的官方发行版。

## 2. 语音模型：SenseVoiceSmall

- 本仓库**不提交模型权重**（`models/` 仅 README 入库）。本机和绿色版使用的三个 ONNX / tokenizer 文件来自已安装的 CapsWriter-Offline 目录，是 SenseVoiceSmall 的 ONNX 推理格式衍生物；本项目没有重新训练模型，也没有修改模型权重。
- 模型权重的条款**不等于**上游推理代码的 MIT 条款。原发布页为 [FunAudioLLM/SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)（ModelScope：`iic/SenseVoiceSmall`）；许可说明现随 [QwenAudio/SenseVoice](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)（原 `FunAudioLLM/SenseVoice` 地址重定向至此）维护。全文副本：[licenses/SenseVoiceSmall-MODEL_LICENSE.md](licenses/SenseVoiceSmall-MODEL_LICENSE.md)。
- 按该模型许可的 2026-12-24/28 版本说明：允许运行、修改、转换与再分发模型衍生权重（明确包括 ONNX、INT8 等），**允许商用**，也允许随安装包分发；不要求公开微调权重或应用源码。分发时须注明来源与作者、保留 SenseVoiceSmall 名称，并随附模型许可；若日后更换模型来源或权重版本，应重新核对。

建议在应用「关于」页、发布说明或随包许可页保留的署名（链接保持完整）：

> SenseVoiceSmall by FunAudioLLM / FunASR, Alibaba Group. [Original model](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) · [FunASR Model License v1.1 and SenseVoiceSmall clarification](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)

## 3. 随程序分发的第三方运行库

下表按构建环境（Python 3.12.16，`.venv`）实际安装并可能被 PyInstaller 收集的组件列示。部分传递依赖只存在于 exe 的内嵌 Python 归档中，因此不都会在 `_internal` 下显示为独立目录；许可文本一并归档在 `licenses/`。

| 组件 | 版本 | 在语落中的用途 | 许可 | 许可原文 / 声明 |
| --- | --- | --- | --- | --- |
| PySide6-Essentials（Qt for Python） | 6.12.1 | 桌面界面、Qt 运行库与插件 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only（本项目按 LGPL-3.0 使用） | [LGPL-3.0.txt](licenses/LGPL-3.0.txt) · [Qt SPDX](licenses/qt/pyside6-essentials-6.12.1.spdx) |
| shiboken6 | 6.12.1 | PySide6 绑定运行库 | 同上，三选一 | [LGPL-3.0.txt](licenses/LGPL-3.0.txt) · [Qt SPDX](licenses/qt/shiboken6-6.12.1.spdx) |
| pynput | 1.8.2 | 全局鼠标、键盘监听与输入注入 | LGPL-3.0 | [LGPL-3.0.txt](licenses/LGPL-3.0.txt) · [副本](licenses/pynput-COPYING.LGPL.txt) |
| six | 1.17.0 | pynput 的依赖 | MIT | [six-LICENSE.txt](licenses/six-LICENSE.txt) |
| NumPy（含 OpenBLAS） | 2.5.5 | 音频数组、重采样与数值运算 | BSD-3-Clause 及其随附的 0BSD、MIT、Zlib、CC0 等组件 | [licenses/numpy/](licenses/numpy/LICENSE.txt) |
| onnxruntime | 1.32.0 | 在本机 CPU 上运行 ONNX 模型 | MIT；二进制另含大量第三方组件 | [MIT](licenses/onnxruntime-LICENSE.txt) · [ThirdPartyNotices](licenses/onnxruntime-ThirdPartyNotices.txt) |
| flatbuffers | 26.12.11 | onnxruntime 相关依赖 | Apache-2.0 | [Apache-2.0.txt](licenses/Apache-2.0.txt) |
| packaging | 26.4 | 依赖环境中的版本/元数据辅助组件 | Apache-2.0 OR BSD-2-Clause | [Apache-2.0.txt](licenses/Apache-2.0.txt) · [BSD-2-Clause](licenses/packaging-LICENSE.BSD.txt) |
| protobuf（含 `_upb` 扩展） | 7.37.1 | 模型/推理相关协议缓冲运行库 | BSD-3-Clause | [protobuf-LICENSE.txt](licenses/protobuf-LICENSE.txt) |
| SentencePiece | 0.2.3 | 分词模型运行时 | Apache-2.0 | [Apache-2.0.txt](licenses/Apache-2.0.txt) |
| sounddevice | 0.5.6 | 麦克风采集（PortAudio） | MIT | [sounddevice-LICENSE.txt](licenses/sounddevice-LICENSE.txt) |
| cffi | 2.1.1 | sounddevice 调用 PortAudio 的 FFI | MIT-0 | [cffi-LICENSE.txt](licenses/cffi-LICENSE.txt) |
| pycparser | 3.12 | cffi 的依赖 | BSD-3-Clause | [pycparser-LICENSE.txt](licenses/pycparser-LICENSE.txt) |
| soundfile | 0.14.0 | 读取/写入 WAV（libsndfile） | BSD-3-Clause；随附 DLL 为 LGPL-2.1 | [soundfile-LICENSE.txt](licenses/soundfile-LICENSE.txt) · [LGPL-2.1.txt](licenses/LGPL-2.1.txt) |
| typing_extensions | 4.16.0 | 类型注解兼容层（传递依赖） | PSF-2.0 | [typing_extensions-LICENSE.txt](licenses/typing_extensions-LICENSE.txt) |
| pypinyin | 0.56.0 | 汉字转拼音 | MIT | [pypinyin-LICENSE.txt](licenses/pypinyin-LICENSE.txt) |
| RapidFuzz | 4.0.1 | 拼音模糊匹配 | MIT | [rapidfuzz-LICENSE.txt](licenses/rapidfuzz-LICENSE.txt) |
| pywin32（win32api 等） | 312 | Windows 事件、进程与系统 API 支持模块 | 随包为 Mark Hammond 的 BSD 风格许可（PyPI 元数据标为 PSF） | [licenses/pywin32/](licenses/pywin32/win32/License.txt) |
| PyInstaller bootloader | 6.22.3 | 打包并随 exe 分发的引导程序（其余 PyInstaller 代码仅在构建期使用） | GPL-2.0-or-later，附允许构建/分发非自由程序的特别例外 | [PyInstaller-COPYING.txt](licenses/PyInstaller-COPYING.txt) |

## 4. 原生库、系统运行库与 Qt 声明

| 组件 | 载体 | 许可 / 说明 |
| --- | --- | --- |
| Qt 6.12.1 运行库、平台/图像/网络插件、翻译 | `_internal/PySide6`、`_internal/shiboken6` | 按 LGPL-3.0 使用；随附 Qt 的 SPDX 运行清单。插件内的第三方代码（含 `opengl32sw.dll` 等）以清单列出的声明为准。若修改 Qt 或 PySide6 本身，须按 LGPL/GPL 提供对应修改源码。 |
| OpenSSL 3 | `libcrypto-3-x64.dll`、`libssl-3-x64.dll` | Apache-2.0，见 [Apache-2.0.txt](licenses/Apache-2.0.txt) |
| OpenBLAS | `numpy.libs/libscipy_openblas64_*.dll` | BSD-3-Clause 等，声明并入 [licenses/numpy/](licenses/numpy/LICENSE.txt) |
| PortAudio（Windows x64 默认版） | `_sounddevice_data/portaudio-binaries/libportaudio64bit.dll` | MIT 风格，Ross Bencina 与 Phil Burk，见 [PortAudio-LICENSE.txt](licenses/PortAudio-LICENSE.txt)、[原作者 README](licenses/PortAudio-README.md)。上游二进制包中的 ASIO 变体涉及 Steinberg ASIO SDK；本项目**不使用也不随包分发** ASIO、32 位、ARM64 或 macOS 变体。 |
| libsndfile | `_soundfile_data/libsndfile_x64.dll` | LGPL-2.1，见 [LGPL-2.1.txt](licenses/LGPL-2.1.txt) |
| CPython 3.12 运行时与标准库扩展 | `python312.dll`、`*.pyd`、`base_library.zip` 等 | PSF-2.0，以及 Python 附带组件（OpenSSL、libffi、expat、zlib、bzip2、liblzma、mpdecimal 等）的声明；合订原文见 [Python-3.12.txt](licenses/Python-3.12.txt) |
| Microsoft Visual C++ 运行库 / OpenMP / Universal CRT | `vcruntime140*.dll`、`msvcp140.dll`、`vcomp140*.dll`、`ucrtbase.dll`、`api-ms-win-crt-*.dll` | Microsoft 可再发行组件许可，随 Qt、ONNX Runtime、SentencePiece 等二进制带入；不属于开源许可，再分发受 Microsoft 可再发行条款约束。 |

## 5. 分发时的注意点

1. **保留整套声明**：复制或发布 `dist/YuLuo/` 时，请整体保留 `licenses/`、本文件、根目录 `LICENSE` 与 `models/` 旁的许可说明；不要只留 exe。
2. **LGPL 组件**（PySide6/shiboken6、pynput、libsndfile）：保留版权与许可声明；提供对应版本的完整源码，或有效的获取方式；允许接收者替换/重新链接这些库并为调试修改进行逆向工程。本项目采用 onedir 结构，Qt 等以独立 DLL 动态加载，请勿改成静态链接或去掉许可文件。pynput 的源码可从其 [PyPI 发布页](https://pypi.org/project/pynput/1.8.2/) 获取；Qt for Python 源码见 [qtproject/pyside-setup](https://code.qt.io/cgit/pyside/pyside-setup.git/) / [PyPI](https://pypi.org/project/PySide6-Essentials/6.12.1/)；libsndfile 源码见 [libsndfile](https://github.com/libsndfile/libsndfile)。如修改上述库再分发，需按对应 LGPL 开放修改部分。
3. **模型权重**：可以随安装包再分发 ONNX 衍生权重，但须保留 SenseVoiceSmall 署名、来源链接与 [模型许可全文](licenses/SenseVoiceSmall-MODEL_LICENSE.md)；模型许可不是 MIT，也不要把它写成“全部 MIT”。将模型单独上传到公开仓库前，需另行核对 Hugging Face / ModelScope 页面当时的条款与权重来源。
4. **打包与发布前复核**：升级 PySide6、ONNX Runtime、sounddevice 等组件后重新导出依赖与许可，确认新版本没有新增限制。`pywin32` 的元数据与随附文本口径不一致，若将来改成直接大量使用其模块，建议再向原项目确认适用文本。
5. **隐私**：`data/` 含本机听写历史、录音与日志，`config.json` 可能含工作目录路径；发布源码或绿色版前请勿提交真实 `data/`、日志截图或带个人路径的截图。本文件仅讨论第三方许可，不替代针对具体发布方式的专业法律意见。

## 6. 归档来源

- Python 运行库与构建依赖的许可来自本仓库 `.venv` 中对应发行版自带的 `licenses/`、`LICENSE`、`COPYING` 与 `ThirdPartyNotices.txt`，除重命名外未改正文。
- CapsWriter-Offline 许可取自上游仓库 `master` 的 `LICENSE`；SenseVoiceSmall 模型许可取自 `QwenAudio/SenseVoice` 的 `MODEL_LICENSE.md`（提交 `995f3f014d60436dd3f0272b1cad4daa6a46d35c`）；PortAudio 许可取自 `PortAudio/portaudio` 的 `LICENSE.txt`，均于 2026-12-28 通过 GitHub API 获取。
- SentencePiece、flatbuffers 等轮子未单独携带许可文件时，归档中使用对应的 Apache-2.0 全文，并在上表注明组件与版本。
