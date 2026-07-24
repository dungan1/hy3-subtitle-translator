# 字幕翻译 CLI demo

本次demo演示两个任务：

1. 英文 TED 字幕翻译为简体中文，并改写为自然的中文演讲口吻；
2. 日文动画字幕翻译为简体中文，并改写为自然的中文影视对白。

录屏时依次展示：原视频、CLI 翻译过程、带中文字幕的新视频。

## 一、项目前准备
## 1. 打开项目

使用 Windows Terminal 打开 PowerShell，并进入项目根目录。

如果是新电脑第一次运行，创建虚拟环境：

```powershell
py -3 -m venv .venv
```

允许当前 PowerShell 窗口执行激活脚本，然后激活环境：

```powershell
cd "文件地址"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1
```

安装项目。每次移动或重命名项目目录后也可以重新执行该命令：

```powershell
python -m pip install -e "."
```

进入 Demo 目录：

```powershell
cd ".\examples\demo"
```

## 2. 配置 API

```powershell
$env:HY3_BASE_URL = "https://tokenhub.tencentmaas.com/v1"
$env:HY3_MODEL = "hy3"
$env:HY3_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "请输入 API Key" -AsSecureString)).Password
```


## 3. 准备短文件变量

这些变量用于隐藏较长的文件名，使正式录屏中的命令更简洁：

```powershell
$tedVideo = Get-Item "*5CvlKCBrPHI*.mp4"
$tedSrt = Get-Item "*5CvlKCBrPHI*.en.srt"
$ghostVideo = Get-Item "GHOST_IN_THE_SHELL_S01E01_01m00s-04m00s.mp4"
$ghostSrt = Get-Item "GHOST_IN_THE_SHELL_S01E01_01m00s-04m00s.ja.srt"

$tedContext = "关于设计思维和创造力的 TED 演讲"
$tedInstruction = "忠实翻译，并改写为自然、清晰、有感染力的中文演讲口吻，句子简洁，适合视频字幕。"

$ghostContext = "科幻动画中的人物对白"
$ghostInstruction = "忠实翻译，并改写为简洁自然的中文影视对白，保持角色语气和专有名词一致。"
```

## 二、开始运行程序

显示项目标题：

```powershell
Write-Host "`nHy3 Subtitle Translator" -ForegroundColor Cyan
Write-Host "多语种字幕翻译与语气重写 CLI Demo`n" -ForegroundColor White
```

展示 CLI 主界面：

```powershell
hy3-subtitle -h
```

准备短文件变量

这些变量用于隐藏较长的文件名，使正式录屏中的命令更简洁：

```powershell
$tedVideo = Get-Item "*5CvlKCBrPHI*.mp4"
$tedSrt = Get-Item "*5CvlKCBrPHI*.en.srt"
$ghostVideo = Get-Item "GHOST_IN_THE_SHELL_S01E01_01m00s-04m00s.mp4"
$ghostSrt = Get-Item "GHOST_IN_THE_SHELL_S01E01_01m00s-04m00s.ja.srt"

$tedContext = "关于设计思维和创造力的 TED 演讲"
$tedInstruction = "忠实翻译，并改写为自然、清晰、有感染力的中文演讲口吻，句子简洁，适合视频字幕。"

$ghostContext = "科幻动画中的人物对白"
$ghostInstruction = "忠实翻译，并改写为简洁自然的中文影视对白，保持角色语气和专有名词一致。"

简单讲解：

> 本项目使用 OpenAI 兼容格式的 Hy3 API 翻译 SRT 字幕，支持源语言设置、目标语言设置、上下文理解和语气重写，并在本地保留原字幕的编号和时间轴。

## 三、Demo 1：英文字幕翻译为中文

### 1. 观看英文原视频


### 2. 展示原字幕信息

```powershell
hy3-subtitle inspect $tedSrt
```

CLI 会用表格显示字幕条数、时间轴、字符数、编码和结构警告。

### 3. 翻译并进行语气重写

```powershell
hy3-subtitle translate $tedSrt `
  -s 英语 `
  -t 简体中文 `
  --style spoken `
  --context $tedContext `
  --instruction $tedInstruction `
  -o ".\TED_English_to_Chinese.srt" `
  --overwrite
```

### 5. 观看英文转中文视频


## 四、Demo 2：日文字幕翻译为中文

### 1. 观看日文原视频


### 2. 展示原字幕信息

```powershell
hy3-subtitle inspect $ghostSrt
```

日文原字幕中的少量时间轴重叠来自原文件，翻译时会继续保留原时间轴。

### 3. 翻译并进行语气重写

```powershell
hy3-subtitle translate $ghostSrt `
  -s 日语 `
  -t 简体中文 `
  --style spoken `
  --context $ghostContext `
  --instruction $ghostInstruction `
  -o ".\GHOST_Japanese_to_Chinese.srt" `
  --overwrite
```

### 4. 观看日文转中文视频


## 五、生成结果

```text
TED_English_to_Chinese.srt
TED_English_to_Chinese.mp4
GHOST_Japanese_to_Chinese.srt
GHOST_Japanese_to_Chinese.mp4
```

