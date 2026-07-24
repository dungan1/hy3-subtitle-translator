# Hy3 Subtitle Translator

一个使用 Hy3 翻译 SRT 字幕的命令行程序。

Hy3 在系统中承担源语言识别、术语分析、批量字幕翻译和语气重写；SRT 的编号、时间戳、排序、缓存和文件写入全部由本地确定性代码处理。

演示材料：

- [CLI 演示步骤](examples/demo/demo.md)
- [演示视频](examples/demo/demo.mp4)
- [英文示例字幕](examples/demo_en.srt)
- [中文示例字幕](examples/demo_zh.srt)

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
py -3 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

`.venv` 只供当前电脑和当前项目路径使用，不应上传到 GitHub。移动或重命名项目目录后，重新执行安装命令即可刷新 CLI 启动器。

## API 配置入口

拿到 API 后设置以下环境变量：

```powershell
$env:HY3_BASE_URL = "https://tokenhub.tencentmaas.com/v1"
$env:HY3_MODEL = "hy3"
$env:HY3_API_KEY = [System.Net.NetworkCredential]::new(
  "",
  (Read-Host "请输入 API Key" -AsSecureString)
).Password
```

输入 API Key 时屏幕不会显示字符，可以避免 Key 进入录屏和 PowerShell 历史。程序不会把 Key 写入日志、缓存或检查点。


## 使用

查看完整帮助：

```powershell
hy3-subtitle -h
hy3-subtitle translate -h
hy3-subtitle doctor
```

在没有 API 时先检查执行计划：

```powershell
hy3-subtitle translate "examples\demo_en.srt" `
  --target-lang 简体中文 `
  --source-lang 英语 `
  --context "简短演示字幕" `
  --style spoken `
  --output ".runtime\demo_output_zh.srt" `
  --dry-run
```

配置 API 后执行真实翻译：

```powershell
hy3-subtitle translate "examples\demo_en.srt" `
  --source-lang 英语 `
  --target-lang 简体中文 `
  --context "简短演示字幕" `
  --style spoken `
  --output ".runtime\demo_output_zh.srt" `
  --overwrite
```

检查 SRT：

```powershell
hy3-subtitle inspect "examples\demo_en.srt"
hy3-subtitle inspect "examples\demo_zh.srt"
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
python -m pytest -q
```

自动化测试不需要 API Key，也不会访问网络。测试包括 SRT 解析/写回、分批、响应校验、缓存、检查点、并发重试、端到端恢复，以及 `examples/demo_en.srt` 和 `examples/demo_zh.srt` 的编号、条数与时间轴一致性回归。

项目还提供一个 3 条字幕的真实接口联调脚本。该脚本使用 `examples/demo_en.srt` 作为输入，并将实时结果写入被 Git 忽略的 `.runtime/live_demo_zh.srt`。它优先读取 `HY3_API_KEY`，仅在本地开发时回退读取已被 `.gitignore` 排除的 `API.md`，且不会打印 Key：

```powershell
python scripts/live_smoke.py
```

仓库中的 [examples/demo_zh.srt](examples/demo_zh.srt) 是已经验证的中文示例结果。2026-07-16 使用腾讯 MaaS `hy3` 接口完成真实联调：首次运行完成 1 个翻译批次、0 次重试；相同配置再次运行时 API 翻译批次为 0，证明分析简报和字幕翻译缓存均生效。

## 隐私

字幕正文会发送到用户配置的远程 API。翻译缓存默认以明文保存在系统用户缓存目录；敏感任务可使用 `--no-cache --no-resume`。
