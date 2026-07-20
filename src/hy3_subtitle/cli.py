from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn
from rich.table import Table

from . import __version__
from .config import AppConfig
from .errors import ProviderError, SubtitleTranslatorError
from .providers.hy3 import Hy3Provider
from .srt.parser import read_srt
from .storage.cache import TranslationCache, default_cache_path
from .translation.service import TranslationService, build_dry_run_plan

if os.name == "nt":
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass

CONTEXT_SETTINGS = {"help_option_names": ["-h", "--help"]}

app = typer.Typer(
    name="hy3-subtitle",
    help=(
        "使用 Hy3（OpenAI Chat Completions 兼容接口）翻译 SRT 字幕。\n\n"
        "程序只让模型处理字幕文本；编号、时间戳、排序、缓存和输出校验均在本地完成。"
    ),
    epilog=(
        "快速开始：\n"
        "  hy3-subtitle translate input.srt -t 简体中文 -s 英语 --dry-run\n"
        "  hy3-subtitle translate input.srt -t 简体中文 -s 英语 --style spoken\n\n"
        "使用 `hy3-subtitle COMMAND -h` 查看某个命令的完整参数。"
    ),
    no_args_is_help=True,
    context_settings=CONTEXT_SETTINGS,
    rich_markup_mode="markdown",
    pretty_exceptions_show_locals=False,
)
cache_app = typer.Typer(
    help="查看或清理本地 SQLite 翻译缓存。",
    no_args_is_help=True,
    context_settings=CONTEXT_SETTINGS,
)
app.add_typer(cache_app, name="cache")
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"hy3-subtitle {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="显示版本号并退出。",
    ),
) -> None:
    """Hy3 多语种 SRT 字幕翻译 CLI。"""


@app.command()
def inspect(
    input_path: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        metavar="INPUT.srt",
        help="需要解析和校验的 SRT 文件。",
    ),
) -> None:
    """检查 SRT 的条数、编码、时长、哈希和结构警告，不调用 API。"""
    try:
        document = read_srt(input_path.resolve())
    except SubtitleTranslatorError as exc:
        console.print(f"[red]错误：{exc}[/red]")
        raise typer.Exit(exc.exit_code)
    table = Table(title="SRT 信息")
    table.add_column("项目")
    table.add_column("值")
    table.add_row("文件", str(document.source_path))
    table.add_row("字幕条数", str(len(document.cues)))
    duration_ms = max(cue.time.end_ms for cue in document.cues)
    hours, remainder = divmod(duration_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds = remainder // 1000
    table.add_row("时间轴终点", f"{hours:02d}:{minutes:02d}:{seconds:02d}")
    table.add_row("文本字符数", str(sum(len(cue.source_text) for cue in document.cues)))
    table.add_row("编码", document.encoding)
    table.add_row("换行符", "CRLF" if document.newline == "\r\n" else "LF")
    table.add_row("SHA-256", document.source_sha256)
    table.add_row("警告数", str(len(document.warnings)))
    console.print(table)
    for warning in document.warnings[:20]:
        console.print(f"[yellow]警告：{warning}[/yellow]")


@app.command()
def translate(
    input_path: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        metavar="INPUT.srt",
        help="待翻译的源 SRT 文件。",
    ),
    target_lang: str = typer.Option(
        ...,
        "--target-lang",
        "-t",
        metavar="LANG",
        help="目标语言，例如：简体中文、English、ja-JP。",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        metavar="OUTPUT.srt",
        help="输出路径；省略时生成 INPUT.<目标语言>.srt。",
    ),
    source_lang: Optional[str] = typer.Option(
        None,
        "--source-lang",
        "-s",
        metavar="LANG",
        help="源语言；省略时先调用 Hy3 自动识别。已知时建议指定，可减少歧义。",
    ),
    context: str = typer.Option(
        "",
        "--context",
        metavar="TEXT",
        help="全局背景，例如“TED 设计类演讲”或“宏观经济学大学课程”。",
    ),
    style: str = typer.Option(
        "neutral",
        "--style",
        metavar="STYLE",
        help="译文风格：neutral（中性）、spoken（口语）、formal（正式）、concise（精简）。",
    ),
    instruction: str = typer.Option(
        "",
        "--instruction",
        metavar="TEXT",
        help="额外要求，例如“保留课程编号”“人名使用英文”。",
    ),
    glossary: Optional[Path] = typer.Option(
        None,
        "--glossary",
        exists=True,
        dir_okay=False,
        readable=True,
        metavar="FILE",
        help="UTF-8 JSON 或含 source,target 表头的 CSV 术语表。",
    ),
    bilingual: bool = typer.Option(
        False,
        "--bilingual",
        help="输出双语字幕：每条先写原文，再写译文。",
    ),
    output_encoding: str = typer.Option(
        "utf-8-sig",
        "--output-encoding",
        metavar="ENCODING",
        help="输出文件编码；默认 utf-8-sig，兼容常见 Windows 播放器。",
    ),
    newline: str = typer.Option(
        "auto",
        "--newline",
        metavar="MODE",
        help="输出换行符：auto（跟随源文件）、lf 或 crlf。",
    ),
    concurrency: int = typer.Option(
        4,
        "--concurrency",
        "-c",
        min=1,
        max=32,
        help="同时进行的 API 请求上限，范围 1..32。",
    ),
    batch_chars: int = typer.Option(
        6000,
        "--batch-chars",
        min=500,
        help="每批目标字幕的字符预算；不会拆开单条字幕。",
    ),
    batch_items: int = typer.Option(
        40,
        "--batch-items",
        min=1,
        help="每批最多包含的字幕条数。",
    ),
    context_before: int = typer.Option(
        4,
        "--context-before",
        min=0,
        help="每批附带的前置参考字幕条数，只供理解、不要求翻译。",
    ),
    context_after: int = typer.Option(
        2,
        "--context-after",
        min=0,
        help="每批附带的后置参考字幕条数，只供理解、不要求翻译。",
    ),
    retries: int = typer.Option(
        4,
        "--retries",
        min=0,
        help="网络错误、限流或坏 JSON 的单批最大重试次数。",
    ),
    timeout: float = typer.Option(
        120.0,
        "--timeout",
        min=1.0,
        help="单次 API 请求超时秒数。",
    ),
    resume: bool = typer.Option(
        True,
        "--resume/--no-resume",
        help="使用输出旁的检查点恢复中断任务。",
    ),
    overwrite: bool = typer.Option(
        False,
        "--overwrite",
        help="允许覆盖已有输出；默认在调用 API 前拒绝覆盖。",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="只解析文件并显示条数、字符数、批次数和输出路径，不调用 API。",
    ),
    use_cache: bool = typer.Option(
        True,
        "--cache/--no-cache",
        help="启用/禁用 SQLite 翻译缓存；敏感字幕可禁用。",
    ),
    cache_path: Optional[Path] = typer.Option(
        None,
        "--cache-path",
        metavar="FILE",
        help="自定义缓存数据库路径。",
    ),
    base_url: Optional[str] = typer.Option(
        None,
        "--base-url",
        envvar="HY3_BASE_URL",
        metavar="URL",
        help="OpenAI 兼容 API 地址；也可设置 HY3_BASE_URL。",
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        envvar="HY3_API_KEY",
        hide_input=True,
        metavar="KEY",
        help="API Key；推荐设置 HY3_API_KEY，避免进入 shell 历史。",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        envvar="HY3_MODEL",
        metavar="NAME",
        help="模型名；默认读取 HY3_MODEL，回退为 hy3。",
    ),
    reasoning_parameter: bool = typer.Option(
        False,
        "--reasoning-parameter/--no-reasoning-parameter",
        help="发送 Hy3 reasoning_effort=no_think 扩展字段；腾讯 MaaS 默认无需开启。",
    ),
) -> None:
    """调用 Hy3 翻译一个 SRT，保留原编号、顺序和时间戳。"""
    config = AppConfig(
        input_path=input_path,
        target_language=target_lang,
        output_path=output,
        source_language=source_lang,
        context=context,
        style=style,
        instruction=instruction,
        glossary_path=glossary,
        bilingual=bilingual,
        output_encoding=output_encoding,
        newline=newline,
        concurrency=concurrency,
        batch_chars=batch_chars,
        batch_items=batch_items,
        context_before=context_before,
        context_after=context_after,
        retries=retries,
        timeout=timeout,
        resume=resume,
        overwrite=overwrite,
        dry_run=dry_run,
        use_cache=use_cache,
        cache_path=cache_path,
        base_url=base_url,
        api_key=api_key,
        model=model,
        enable_reasoning_parameter=reasoning_parameter,
    )
    try:
        config.normalized()
        config.validate(require_provider=not dry_run)
        if dry_run:
            plan = build_dry_run_plan(config)
            console.print("[green]Dry run 完成，不会调用 API。[/green]")
            console.print(f"字幕：{plan['cues']} 条；字符：{plan['characters']}；批次：{plan['batches']}")
            console.print(f"输出：{plan['output']}")
            return

        assert config.base_url and config.api_key and config.model
        provider = Hy3Provider(
            base_url=config.base_url,
            api_key=config.api_key,
            model=config.model,
            timeout=config.timeout,
            enable_reasoning_parameter=config.enable_reasoning_parameter,
        )
        with TranslationCache(config.cache_path, enabled=config.use_cache) as cache:
            with Progress(
                TextColumn("{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("翻译", total=1)

                def on_progress(completed: int, total: int, message: str) -> None:
                    progress.update(task, completed=completed, total=total, description=message)

                service = TranslationService(provider, cache=cache, progress=on_progress)
                report = asyncio.run(service.translate(config))
        console.print(f"[green]翻译完成：{report.output_path}[/green]")
        console.print(
            f"字幕 {report.cue_count} 条，API 批次 {report.api_batches}，"
            f"缓存命中 {report.cache_hits}，重试 {report.retries}"
        )
        if report.usage.total_tokens:
            console.print(f"Token：{report.usage.total_tokens}")
        for warning in report.warnings[:20]:
            console.print(f"[yellow]警告：{warning}[/yellow]")
    except SubtitleTranslatorError as exc:
        console.print(f"[red]错误：{exc}[/red]")
        raise typer.Exit(exc.exit_code)
    except KeyboardInterrupt:
        console.print("[yellow]已中断；成功批次已保存，可使用相同命令恢复。[/yellow]")
        raise typer.Exit(130)


@app.command()
def doctor(
    check_api: bool = typer.Option(
        False,
        "--check-api",
        help="向模型发送一个极小请求以验证鉴权和连通性；会产生少量 token。",
    ),
    base_url: Optional[str] = typer.Option(
        None, "--base-url", envvar="HY3_BASE_URL", metavar="URL", help="覆盖 API 地址。"
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        envvar="HY3_API_KEY",
        hide_input=True,
        metavar="KEY",
        help="覆盖 API Key；推荐使用 HY3_API_KEY。",
    ),
    model: Optional[str] = typer.Option(
        None, "--model", envvar="HY3_MODEL", metavar="NAME", help="覆盖模型名。"
    ),
    timeout: float = typer.Option(30.0, "--timeout", min=1.0, help="API 检查超时秒数。"),
) -> None:
    """检查 Python、API 配置和缓存位置；可选执行真实 API 连通性测试。"""
    resolved_base_url = base_url or os.getenv(
        "HY3_BASE_URL", "https://tokenhub.tencentmaas.com/v1"
    )
    resolved_key = api_key or os.getenv("HY3_API_KEY")
    resolved_model = model or os.getenv("HY3_MODEL", "hy3")
    table = Table(title="运行环境检查")
    table.add_column("项目")
    table.add_column("状态")
    table.add_column("值")
    table.add_row("CLI 版本", "OK", __version__)
    table.add_row("Python", "OK", sys.version.split()[0])
    table.add_row("API 地址", "OK" if resolved_base_url else "缺失", resolved_base_url or "-")
    table.add_row("模型", "OK", resolved_model)
    table.add_row("API Key", "OK" if resolved_key else "未配置", "已设置" if resolved_key else "-")
    table.add_row("缓存路径", "OK", str(default_cache_path()))
    console.print(table)

    if not check_api:
        console.print("提示：添加 [bold]--check-api[/bold] 可执行真实连通性测试。")
        return
    if not resolved_key:
        console.print("[red]API 检查失败：请设置 HY3_API_KEY 或传入 --api-key。[/red]")
        raise typer.Exit(5)
    provider = Hy3Provider(
        base_url=resolved_base_url,
        api_key=resolved_key,
        model=resolved_model,
        timeout=timeout,
    )
    try:
        response = asyncio.run(
            provider.complete(
                [
                    {
                        "role": "user",
                        "content": "Reply with exactly OK. This is a connectivity check.",
                    }
                ]
            )
        )
    except ProviderError as exc:
        console.print(f"[red]API 检查失败：{exc}[/red]")
        raise typer.Exit(exc.exit_code)
    tokens = response.usage.total_tokens if response.usage else "不可用"
    console.print(f"[green]API 检查成功。[/green] model={resolved_model}，tokens={tokens}")


@cache_app.command("stats")
def cache_stats(
    cache_path: Optional[Path] = typer.Option(
        None, "--cache-path", metavar="FILE", help="自定义缓存数据库路径。"
    ),
) -> None:
    """显示翻译条目数、分析简报数和缓存文件位置。"""
    with TranslationCache(cache_path) as cache:
        stats = cache.stats()
        console.print(f"缓存文件：{cache.path}")
        console.print(f"翻译条目：{stats['translations']}；分析简报：{stats['analysis_briefs']}")


@cache_app.command("clear")
def cache_clear(
    cache_path: Optional[Path] = typer.Option(
        None, "--cache-path", metavar="FILE", help="自定义缓存数据库路径。"
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="跳过交互确认。"),
) -> None:
    """清空本地翻译结果和分析简报；不会删除任何 SRT 文件。"""
    path = cache_path or default_cache_path()
    if not yes and not typer.confirm(f"清空缓存 {path}？"):
        raise typer.Abort()
    with TranslationCache(path) as cache:
        cache.clear()
    console.print("[green]缓存已清空。[/green]")


if __name__ == "__main__":
    app()
