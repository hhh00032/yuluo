# 语落 YuLuo v1.0.0

按住说，松手成字。一个安静、纯本地、单进程的 Windows 语音听写工具。

## 下载

- **免安装绿色版（Windows 10/11 x64）**：`YuLuo-v1.0.0-win-x64-portable.zip`（约 483 MiB）
- **SHA-256**：`83d9452cb85c00e382adc605bafdd4ff6c9f2ca819420c18c6c8220f8ab66eff`
- 同名 `.sha256` 文件随 Release 附件提供。

将 ZIP **完整解压**到任意可写目录，双击 `YuLuo\YuLuo.exe` 即可，无需安装 Python 或下载模型。首次启动会花几秒在后台加载 SenseVoice 模型；托盘图标出现、设置页右上角显示「准备就绪」后即可按住鼠标 X2 说话。

配置、听写历史、录音和日志都保存在解压目录内的 `data\`。首次启动自带一份干净的默认数据，不包含开发者的历史、录音、日志或密钥。请保留整个 `YuLuo` 文件夹，不要只移动 exe。当前程序未做代码签名，Windows SmartScreen 可能提示未知发布者。

## 本次版本

- **中文 / English 双语界面**：在「语音设置 → 语言与外观」即时切换；界面语言与识别语言互不影响。
- **白色 / 黑色双外观**：白色为当前默认，黑色使用近黑背景、炭灰卡片与完整适配的浅色文字、按钮和历史列表；暖橙只用于正在聆听的状态。
- **本地识别**：单进程内运行 SenseVoice-Small ONNX，支持自动、中文、英文、日语、韩语和粤语；听写不联网、不上传，不监听本地 WebSocket 端口。
- **好用的唤醒键**：默认鼠标 X2；支持 Caps Lock、右 Alt、F2 及自定义键盘/鼠标键。唤醒键的点击被完整接管，短按只取消，不会误点到光标下的内容；自定义键悬停后可点小叉删除。
- **历史与录音**：历史保留最近 200 条文字，支持复制、重新输入、展开长文；可选保存的 WAV 可在历史里直接播放或停止，也可从设置页打开录音文件夹。
- **热词与规则**：拼音近音热词纠错、正则/文本替换；说明精简对齐，修改后从下一句生效。
- **安静的反馈**：文字输入本身就是反馈，悬浮提示默认关闭；可在设置中开启。

## 许可与致谢

项目原创代码采用 [MIT License](../LICENSE)。识别引擎适配、音素热词与规则替换部分复用/改写自 [HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline)；语音模型为 FunAudioLLM / FunASR 的 SenseVoice-Small，遵循其专门的[模型许可](../licenses/SenseVoiceSmall-MODEL_LICENSE.md)。PySide6、pynput、onnxruntime 等组件许可见包内 `licenses\`、[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) 与 [models/README.md](../models/README.md)。

---

# YuLuo v1.0.0 — English

Hold to speak. Release to type. A quiet, local-first, single-process voice dictation app for Windows.

## Download

- **Portable build (Windows 10/11 x64)**: `YuLuo-v1.0.0-win-x64-portable.zip` (about 483 MiB)
- **SHA-256**: `83d9452cb85c00e382adc605bafdd4ff6c9f2ca819420c18c6c8220f8ab66eff`
- A matching `.sha256` checksum file is attached to this release.

Extract the **whole ZIP** into any writable folder and run `YuLuo\YuLuo.exe`. No Python installation or model download is needed. The first launch loads the SenseVoice model in the background for a few seconds. Wait for the tray icon and the **Ready** pill, then hold Mouse X2 and speak.

Settings, history, recordings and logs live inside the extracted `data\` folder. The release starts with clean defaults and contains no developer history, recordings, logs or secrets. Keep the entire `YuLuo` folder together. This build is not code-signed, so Windows SmartScreen may warn about an unknown publisher.

## Highlights

- **Chinese / English interface** with instant switching; interface language is independent from recognition language.
- **White / Black appearances**: the default light look and a complete near-black theme with charcoal cards, pastel text and adapted controls. Warm orange appears only while listening.
- **On-device recognition** with SenseVoice-Small ONNX in one process: auto, Chinese, English, Japanese, Korean and Cantonese. Dictation is offline, never uploaded, and does not listen on a local WebSocket port.
- **Thoughtful wake keys**: Mouse X2 by default; Caps Lock, Right Alt, F2, or custom keys. The active mouse button is fully captured, so a short tap cancels without clicking through; hover a custom key to reveal its delete cross.
- **History and recordings**: the latest 200 text entries can be copied, retyped or expanded. Optional WAV recordings play and stop directly in history, or open from Settings.
- **Hotwords and replacement rules**, with compact aligned guides and changes applied from the next phrase.
- **Quiet feedback**: typed text is the feedback; the floating status hint is off by default and optional.

## License and credits

Original YuLuo code is released under the [MIT License](../LICENSE). Recognition-engine integration, pinyin hotword correction and rule replacement adapt or reuse [HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline). SenseVoice-Small is by FunAudioLLM / FunASR under its own [model license](../licenses/SenseVoiceSmall-MODEL_LICENSE.md). See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), the bundled `licenses\` folder and [models/README.en.md](../models/README.en.md) for other components.
