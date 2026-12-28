# 模型目录

模型权重体积较大，不纳入 Git 版本管理（见根目录 `.gitignore`），只保存在本机 D 盘。

语落 v1.0.0 使用 **SenseVoice-Small**（ONNX 导出）作为本地识别模型，需要
`models/SenseVoice-Small/` 下这三个文件：

| 文件 | 大小（本机副本） | 作用 |
| --- | --- | --- |
| `SenseVoice-Encoder.fp16.onnx` | 约 447 MB | 编码器 |
| `SenseVoice-CTC.fp16.onnx` | 约 25.7 MB | CTC 解码头 |
| `tokenizer.bpe.model` | 约 377 KB | SentencePiece 分词模型 |

## 来源与许可

这三个文件在开发时从本机已安装的 CapsWriter-Offline 程序目录复制而来，是 **SenseVoiceSmall** 的 ONNX
推理格式衍生物；没有上传到本仓库或远端仓库。模型由 FunAudioLLM / FunASR（阿里巴巴集团）发布，
**不适用本项目的 MIT 许可**，而适用专门的模型许可。

- 原模型：[FunAudioLLM/SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)
- 许可说明与全文（随仓库副本）：[licenses/SenseVoiceSmall-MODEL_LICENSE.md](../licenses/SenseVoiceSmall-MODEL_LICENSE.md)
- 上游说明：[QwenAudio/SenseVoice · MODEL_LICENSE.md](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)

按 2026-12-28 核对的许可版本（FunASR Model Open Source License v1.1 及 SenseVoiceSmall 补充说明）：
允许运行、修改、转换和再分发原始或衍生权重（明确包括 ONNX、INT8），允许商用，也允许随安装包分发；
不要求公开应用源码。对外分发包含模型文件的安装包时，请保留「SenseVoiceSmall by FunAudioLLM / FunASR,
Alibaba Group」的署名、原模型与许可链接，并附上许可全文。更完整的组件清单见根目录
[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)。

## 路径规则

- 源码运行（`python -m yuluo`）：默认读取 `<仓库>/models/SenseVoice-Small/`。
- 打包运行（`dist/YuLuo/YuLuo.exe`）：默认读取可执行文件旁的 `models/SenseVoice-Small/`。
  `scripts/build.ps1` 构建时会把模型复制到 `dist/YuLuo/models/`。
- 也可用 `--models-dir` 参数或环境变量 `YULUO_MODELS_DIR` 指定其它位置。

如果缺少上述任意一个文件，界面会显示「引擎错误」并给出缺失文件提示，不会影响历史记录与设置数据。
