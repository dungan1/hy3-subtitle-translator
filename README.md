# Hy3 Subtitle Translator

一个使用 Hy3翻译 SRT 字幕的命令行程序。

Hy3 在系统中承担源语言识别、术语分析、批量字幕翻译和语气重写；SRT 的编号、时间戳、排序、缓存和文件写入全部由本地确定性代码处理。

详细文档：


## 当前能力

- 自动识别或手工指定源语言；
- 用户指定任意目标语言；
- 背景说明、风格预设、自定义翻译要求和术语表；
- 保留字幕编号、时间戳和顺序；
- 批量翻译、异步并发和指数退避重试；
- SQLite 单条缓存和 JSON 断点恢复；
- 单语或双语 SRT 输出；
- 写出后重新解析校验，避免生成结构损坏的字幕；
- `dry-run`、SRT 检查和缓存管理命令。
- 所有命令支持 `-h` 和 `--help`；
- `doctor` 环境检查和可选 API 连通性测试。

## 安装

项目要求 Python 3.10+：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

## API 配置入口

拿到 API 后设置以下环境变量：

```powershell
$env:HY3_BASE_URL = "https://tokenhub.tencentmaas.com/v1"
$env:HY3_API_KEY = "你的-key"
$env:HY3_MODEL = "hy3"
```

也可以在单次命令中传入：

```powershell
hy3-subtitle translate input.srt -t 中文 `
  --base-url "https://你的接口地址/v1" `
  --api-key "你的-key" `
  --model "hy3"
```

推荐使用环境变量，避免 Key 留在 shell 历史中。程序不会把 Key 写入日志、缓存或检查点。

当前默认不发送额外推理参数，与 `API.md` 给出的腾讯 MaaS 示例保持一致。如果服务确认支持并希望显式启用 Hy3 的 `reasoning_effort=no_think`，添加：

```powershell
--reasoning-parameter
```

## 使用

查看完整帮助：

```powershell
hy3-subtitle -h
hy3-subtitle translate -h
hy3-subtitle doctor
```

在没有 API 时先检查执行计划：

```powershell
hy3-subtitle translate "参考样例\01 - Lecture 1： Introduction to 14.02 Principles of Macroeconomics.srt" `
  --target-lang 中文 `
  --source-lang 英语 `
  --context "MIT 宏观经济学入门课程" `
  --style spoken `
  --dry-run
```

真实翻译：

```powershell
hy3-subtitle translate input.srt `
  --target-lang 简体中文 `
  --context "大学宏观经济学课程" `
  --style spoken `
  --concurrency 4
```

检查 SRT：

```powershell
hy3-subtitle inspect input.srt
```

查看与清理缓存：

```powershell
hy3-subtitle cache stats
hy3-subtitle cache clear
```

## 术语表

JSON：

```json
{
  "macroeconomics": "宏观经济学",
  "Federal Reserve": "美联储"
}
```

或 CSV：

```csv
source,target
macroeconomics,宏观经济学
Federal Reserve,美联储
```

通过 `--glossary glossary.json` 载入。用户术语覆盖模型自动提取的术语。

## 测试

```powershell
python -m pytest
```

测试全部使用 Fake Provider，不需要 API Key，也不会访问网络。测试包括 SRT 解析/写回、分批、响应校验、缓存、检查点、并发重试、端到端恢复，以及 406 条参考字幕的结构回归。

项目还提供一个 3 条字幕的真实接口联调脚本。它优先读取 `HY3_API_KEY`，仅在本地开发时回退读取已被 `.gitignore` 排除的 `API.md`，且不会打印 Key：

```powershell
python scripts/live_smoke.py
```

2026-07-16 已使用腾讯 MaaS `hy3` 接口验证：首次运行完成 1 个翻译批次、0 次重试，生成 [examples/demo_zh.srt](examples/demo_zh.srt)；相同配置再次运行 API 翻译批次为 0，证明分析简报和字幕翻译缓存均生效。

## 隐私

字幕正文会发送到用户配置的远程 API。翻译缓存默认以明文保存在系统用户缓存目录；敏感任务可使用 `--no-cache --no-resume`。

## CodeBuddy 协作记录

当前项目骨架、SRT 处理、OpenAI 兼容 Provider、翻译调度、缓存恢复、CLI 和测试由 Codex 根据项目设计文档协作生成，后续在实际 API 联调中继续记录人工修改和工具协作内容。
