<div align="center">
  <img src="assets/app_icon_256.png" width="92" alt="语落应用图标">
  <h1>语落 · YuLuo</h1>
  <p><strong>按住说，松手成字。</strong><br>安静、纯本地、单进程的 Windows 语音听写工具。</p>
  <p>简体中文 ｜ <a href="README.en.md">English</a></p>
  <p>
    <img alt="Platform: Windows 10/11 x64" src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-111111?style=flat-square">
    <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-333333?style=flat-square">
    <img alt="Interface: Chinese and English" src="https://img.shields.io/badge/UI-%E4%B8%AD%E6%96%87%20%2F%20English-444444?style=flat-square">
    <img alt="Local ONNX inference" src="https://img.shields.io/badge/Inference-Local%20ONNX-222222?style=flat-square">
    <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-555555?style=flat-square">
  </p>
</div>

![语落语音设置界面：中文界面，白色外观](docs/images/home.png)

<p align="center"><sub>中文界面 · 白色外观。截图来自离屏冒烟测试，历史条目、自定义按键与录音均为示例数据。</sub></p>

语落把原本分开的「识别服务」和「输入客户端」收进同一个桌面程序。聊天、写文档、记笔记时，按住唤醒键说一句话，松开后文字直接在光标处出现——不用切窗口、开网页或登录账号。

## 为什么是语落

- **一个进程，一个托盘图标。** 界面、音频、识别与文字输出都在同一个程序里；不监听本地 WebSocket 端口，没有隐藏的识别子进程，退出后不残留后台服务。
- **按住说，松手成字。** 默认唤醒键是鼠标 X2 侧键，也可以改用 Caps Lock、右 Alt、F2，或录入自己的键盘键、鼠标键。鼠标唤醒键会被完整接管：短按只会取消，不会补发点击、前进/后退，也不会点到光标下的内容。
- **本地识别，不联网。** 使用本机 ONNX 版 SenseVoice-Small，在松开唤醒键后完成识别；支持自动、中文、英文、日语、韩语和粤语。语音不离开这台电脑。
- **认识你的名字，也记得你的写法。** 热词库用于常见的听错词，例如教过「语落」后把「雨落」纠正回来；替换规则把识别结果改成固定写法，例如 `毫安时 = mAh`、`赫兹 = Hz`。两者都只修改之后的听写，不改写已经保存的历史。
- **历史留得住，也能听回自己的声音。** 听写历史保留最近 200 条文字，可复制、重新输入或展开长文。可选的 WAV 录音独立留存，在历史里直接播放或停止，也能从设置页打开录音文件夹。
- **中文 / English，两种界面语言。** 中文界面与英文界面随时切换、立即生效；识别语言仍可单独选择，不需要重装软件。
- **白色 / 黑色，两种安静的外观。** 默认白色，也可在设置里换成近黑背景、炭灰卡片的黑色外观；文字、按钮、历史、悬浮提示与图标一起适配。暖橙只用于「正在聆听」的状态，停止后恢复中性的黑白灰。

## 界面预览

以下为中文界面与白色外观，截图中的历史、按键与录音均为示例数据。

| 正在聆听 | 听写历史 |
| --- | --- |
| ![正在聆听：顶部横条与状态胶囊变为暖橙](docs/images/listening.png) | ![听写历史：文字与录音时间线](docs/images/history.png) |
| **热词与规则** | **关于语落** |
| ![热词与规则：精简对齐的速查提示与文本示例](docs/images/hotwords.png) | ![关于语落：本机文件与致谢](docs/images/about.png) |

<details>
<summary>黑色外观预览</summary>
<p align="center">
  <img src="docs/images/dark.png" width="49%" alt="中文界面，黑色外观的语音设置页">
  <img src="docs/images/dark-listening.png" width="49%" alt="中文界面，黑色外观下正在聆听">
</p>
</details>

英文 README 使用实际英文界面截图：[English interface →](README.en.md)

## 快速开始

当前版本为 **v1.0.0**。前往 [GitHub Releases](https://github.com/hhh00032/yuluo/releases/latest) 下载 Windows x64 免安装绿色版（ZIP，解压即用），也可以从源码运行或在本地构建。

```powershell
# 解压下载的 ZIP 后，在解压目录运行
.\YuLuo\YuLuo.exe

# 或在源码目录本地构建完成后
.\dist\YuLuo\YuLuo.exe
```

首次打开大约需要 2～4 秒在后台加载模型。托盘图标可用后，确认右上角显示「准备就绪」，顶部横条显示「按住说话」即可开始。

1. 把光标放到要输入文字的聊天框、编辑器或笔记里。
2. **按住鼠标 X2 说话，松开。** 不足约 0.3 秒的短按或没有声音会被忽略。
3. 识别完成后，文字自动键入当前光标处；如果焦点停在语落窗口内，会先切回刚才的外部窗口。
4. 如果自动输入失败，文字仍在「听写历史」最上面一条，可以点「复制」或「重新输入」。

托盘右键菜单：**打开语落 / 暂停听写 / 重新输入最近一条 / 退出语落**。暂停听写时，唤醒键恢复普通用途；需要彻底退出后台，请用托盘菜单的「退出语落」。

## 使用说明

### 唤醒键

打开「语音设置」→「唤醒方式」。

- 第一行是 **Caps Lock / 右 Alt / F2** 三个预设键，点一下即可切换。
- 第二行「自定义：」后是已经保存的自定义键。默认的**鼠标 X2** 是第一个自定义键；点末尾的 **＋** 进入录入（＋变为高对比、其他标签变淡），按下想用的键盘键或鼠标键即可。右键、中键、X1、X2 都可以；左键或 Esc 取消录入。
- 新键会作为新标签留在 **＋** 前并立即启用；重新录入已有的键不会重复，只会切换过去。同一时间只有一个唤醒键生效，当前键以高对比显示。
- 需要删除自定义键时，把鼠标停在它的标签上约半秒，右下角会出现一个小叉；点小叉只删除这个键。录入过程中不会出现小叉。
- 作为唤醒键的鼠标键会被完整拦截，按下和抬起只用于说话；未被选中的键和鼠标左键始终正常。暂停听写、退出或切换唤醒键后，原按键立即恢复系统用途。

### 识别、输出与听写习惯

- **识别语言**：自动识别，或指定中文、英文、日语、韩语、粤语。它与「界面语言」互不影响。
- **输出方式**：「直接输入」模拟键入到当前光标；个别应用不接受模拟键入时，可改用「剪贴板粘贴」。输入失败的文字仍可从历史复制或重新输入。
- **收起句末标点**：去掉每句末尾多余的逗号、句号，句中标点不动。
- **保存听写记录**：按天写入本机 Markdown 记录，默认开启；它不等同于听写历史，历史中的文字始终保留最近 200 条。
- **同时保存录音**：默认关闭。开启后新听写会另存为 WAV，不影响文字，也不会在关闭后删除已有 WAV。
- **录音时显示悬浮提示**：默认关闭。文字输入本身就是反馈；开启后屏幕下方会显示聆听、识别与结果浮层。

### 热词与规则

热词库与替换规则都在「热词与规则」页，修改后点各自的保存按钮，从下一句话开始生效。`#` 开头的行是注释，不参与识别或替换。

**热词库**每行一个词，同一事物的不同读法用 `|` 分隔：

```text
语落
CapsWriter
阿尼亚 | 阿尼亚
# 注释
```

热词纠错以中文拼音近音为主，适合人名、品牌和常说的专有名词；它提高命中率但不保证每次命中。英文大小写、单位和固定格式更适合用替换规则。

**替换规则**每行一条 `查找内容 = 替换内容`，等号两边各留一个空格：

```text
毫安时 = mAh
赫兹 = Hz
语落\s*语音 = 语落语音
# 注释
```

左边通常直接写普通文字，也可以用正则表达式描述一类写法；规则从上到下依次执行，匹配到就一定替换。

### 语言、外观、历史与录音

- **语言与外观**卡片位于「语音设置」页顶部、细长的「按住说话」横条与「唤醒方式」之间。可分别选择界面语言（简体中文 / English）和背景颜色（白色 / 黑色）；切换立即生效并自动保存。界面语言、背景颜色和识别语言三者互不影响。
- 听写历史中，有文字和录音的记录显示「播放」；只有录音的条目显示「仅录音 · 时长」。播放中当前行显示为「停止」，同一时间只播放一条，切换页面或开始新听写会停止播放。录音缺失或损坏时只提示无法播放，不影响文字。
- 录音保存在本机 `audio\YYYYMMDD-HHmmss-ffffff.wav`，格式为 16 kHz 单声道 PCM WAV。也可以在「语音设置」的「同时保存录音」一行点「打开录音文件夹」。
- 历史里的长文字默认折叠，可点「展开全文」/「收起」；未自动输入的文字会有标注。文字历史清理不会删除独立保存的录音。

## 数据放在哪

语落采用便携式数据目录：配置、记录、日志、录音与模型都跟随程序，不写注册表，也不依赖 AppData 或网络。

| 内容 | 绿色版（`dist\YuLuo\`） | 从源码运行（仓库根目录） |
| --- | --- | --- |
| 配置与偏好 | `data\config.json` | `.runtime\config.json` |
| 按天听写记录 | `data\records\YYYY-MM-DD.md` | `.runtime\records\YYYY-MM-DD.md` |
| 可选录音 | `data\audio\*.wav` | `.runtime\audio\*.wav` |
| 运行日志 | `data\logs\yuluo.log` | `.runtime\logs\yuluo.log` |
| 语音模型 | `models\SenseVoice-Small\` | `models\SenseVoice-Small\` |

界面语言（`ui_language`）与背景（`theme`）同样保存在 `config.json`。可用 `--data-dir` / `--models-dir` 或环境变量 `YULUO_DATA_DIR` / `YULUO_MODELS_DIR` 改到其他位置；`--hidden` 仅驻留托盘，`--version` 打印版本。绿色版整个 `dist\YuLuo` 文件夹可以复制到其他磁盘使用。

## 从源码运行

**环境要求**：Windows 10/11 x64、Python 3.12（本项目在 3.12.16 下开发验证）、可用麦克风与桌面会话，以及 [uv](https://docs.astral.sh/uv/)。下面把虚拟环境、缓存与临时文件全部放在仓库内，避免写到 C 盘用户目录。

```powershell
$repo = "D:\path\to\my-first-repo"  # 换成你的仓库路径
Set-Location -LiteralPath $repo
$env:UV_CACHE_DIR = "$repo\.cache\uv"
$env:TEMP = "$repo\.tmp"; $env:TMP = "$repo\.tmp"; $env:PIP_CACHE_DIR = "$repo\.cache\pip"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$repo\src"

# 安装运行、测试与构建依赖到仓库内的 .venv
uv sync --extra dev --extra build

# 运行
& "$repo\.venv\Scripts\python.exe" -m yuluo
```

**模型权重不随 Git 仓库分发。** 首次克隆后，请按 [models/README.md](models/README.md) 把三个文件放入 `models\SenseVoice-Small\`：编码器（约 447 MB）、CTC 解码头（约 25.7 MB）和分词模型（约 377 KB）。

### 测试

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
$env:TEMP = "$repo\.tmp"; $env:TMP = "$repo\.tmp"
$env:PYTHONDONTWRITEBYTECODE = "1"
& "$repo\.venv\Scripts\python.exe" -m pytest -q --basetemp "$repo\.tmp\pytest-tmp" -o cache_dir="$repo\.cache\pytest"
```

当前共 **124 个自动化用例**，覆盖配置校验与旧配置迁移、自定义唤醒键的录入/切换/悬停删除与鼠标拦截、音频采集、SenseVoice 推理、拼音热词、正则替换、输出目标保护、历史/记录/独立录音的持久化与合并、WAV 回放、中英双语与双主题即时切换、四页界面、悬浮提示实际绘制颜色与文字对比度等。`QT_QPA_PLATFORM=offscreen` 只用于无屏测试；真实运行会使用 Windows 平台插件。

### 重新打包

```powershell
powershell -ExecutionPolicy Bypass -File "$repo\scripts\build.ps1"
```

脚本把图标生成、PyInstaller 配置、缓存与临时目录都定向到仓库内，使用 onedir 模式输出到 `dist\YuLuo\`（不在运行时解压到 C 盘临时目录），并复制模型、许可原文与第三方声明。产物约 640 MB，其中模型约 452 MB；`models/`、`.venv/`、`dist/` 与缓存都被 `.gitignore` 忽略。

## 项目结构

```text
yuluo/
├─ src/yuluo/
│  ├─ app.py              # 命令行参数、单实例、QApplication 启动与优雅退出
│  ├─ controller.py       # 唤醒→录音→识别→后处理→输出→记录 的编排
│  ├─ audio.py            # 麦克风采集（16 kHz 单声道），环形缓冲与电平
│  ├─ trigger.py          # 全局鼠标/键盘唤醒，按下/松开/短按取消
│  ├─ trigger_spec.py     # 预设键、自定义键/鼠标的标识、名称与校验
│  ├─ engine_thread.py    # 单进程内的后台识别线程（队列 + 信号）
│  ├─ output.py           # 自动输入 / 剪贴板粘贴、目标窗口判断
│  ├─ recordings.py       # 独立录音扫描、时长与历史时间线
│  ├─ playback.py         # 单轨 WAV 回放、系统后端与停止清理
│  ├─ i18n.py             # 中文 / English 界面文案
│  ├─ config.py / paths.py / postprocess.py / logging_setup.py
│  ├─ inference/          # SenseVoice ONNX 推理（编码器 + CTC + 分词）
│  ├─ hotword/            # 拼音热词纠错与正则替换（基于 CapsWriter 组件）
│  └─ ui/                 # 双语双主题界面、控件、主窗口、常驻 HUD、应用图标
├─ assets/                # app_icon.svg 与生成的 ico/png
├─ models/                # 本地模型不入库，仅保留说明
├─ packaging/             # YuLuo.spec、PyInstaller 入口
├─ scripts/               # make_icon.py、build.ps1
├─ tests/                 # pytest 自动化用例
├─ docs/images/           # 中文与英文界面真实截图
├─ licenses/              # 上游、模型与第三方运行库的许可原文和 Qt SPDX 清单
├─ LICENSE、THIRD_PARTY_NOTICES.md、README.md、README.en.md、pyproject.toml
└─ dist/YuLuo/            # 本机构建产物（被忽略，不推送）
```

## 设计边界

- **只做本地听写本身**：没有接入 LLM 润色、远程服务端/多机客户端、其他 ASR 引擎或边说边出字的流式识别；SenseVoice 在松开唤醒键后识别。
- **热词以中文近音纠错为主**：英文大小写、单位和固定格式交给替换规则；热词过多会线性增加匹配耗时，建议只放真正常用的专有名词。
- **唤醒键是全局监听**：运行期间会监听所选的鼠标或键盘唤醒键；暂停听写或退出后立即恢复普通用途。
- **尚未做代码签名与安装器**：当前是免安装绿色版；复制到其他电脑后如遇 SmartScreen 提示，属于未签名程序的常见情况，请自行决定是否信任。
- **不同应用的输入兼容性不同**：个别以管理员身份运行或使用特殊输入框的程序可能拒绝模拟键入，此时改用「剪贴板粘贴」，或从历史复制文字。
- **平台范围**：仅支持 Windows 10/11 x64。

## 许可与致谢

- **语落自身编写的代码**以 **MIT License** 发布，见 [LICENSE](LICENSE)。入口、界面、音频采集、全局唤醒、文字输出、录音回放与打包脚本由本项目编写。
- **CapsWriter-Offline**：识别引擎适配、音素热词纠错（`PhonemeCorrector`、`FastRAG` 等）与正则替换（`RuleCorrector`）组件改写/复用了 [HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline) 的 MIT 代码，Copyright (c) 2026 Haujet Zhao。语落是独立项目，不是它的官方发行版；对应源码保留了来源注释，上游 MIT 原文见 [licenses/CapsWriter-Offline-LICENSE.txt](licenses/CapsWriter-Offline-LICENSE.txt)。
- **SenseVoiceSmall** 语音模型由 FunAudioLLM / FunASR（阿里巴巴集团）发布，**不适用本项目的 MIT 许可**，而适用专门的[模型许可](licenses/SenseVoiceSmall-MODEL_LICENSE.md)：允许运行、修改、转换与再分发 ONNX/INT8 等衍生权重（包括随安装包分发）及商用，但须保留模型名称与出处并随附许可。本仓库不提交权重，只保存本机 ONNX 副本的使用说明，见 [models/README.md](models/README.md)。
- 桌面界面使用 **PySide6**（LGPL-3.0），全局鼠标键盘监听使用 **pynput**（LGPL-3.0），界面图标为项目自绘；还随附其他 MIT、BSD、Apache-2.0 等组件。完整组件清单、用途与分发注意点见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)；随包许可原文在 `licenses/`，并在构建时复制到 `dist\YuLuo\licenses\`。

---

<p align="center"><sub>语落 YuLuo · 按住说，松手成字。</sub></p>
