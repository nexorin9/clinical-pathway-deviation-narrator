"""
命令行入口模块 - Typer CLI 工具
支持 detect、narrate、report 三个子命令
"""
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

# 添加项目根目录到 Python 路径（支持直接运行和模块运行）
import os
project_root = str(Path(__file__).parent.parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入所需模块（使用包内导入）
from clinical_pathway_narrator.data.parsers import parse_pathway
from clinical_pathway_narrator.data.loaders import load_patients
from clinical_pathway_narrator.engine.detector import DeviationDetector
from clinical_pathway_narrator.llm.narrator import (
    NarrativeGenerator,
    NarrativeOutput,
    LLMProvider,
)
from clinical_pathway_narrator.report.console import ConsoleReporter
from clinical_pathway_narrator.report.html import HTMLReporter

app = typer.Typer(
    name="cpdn",
    help="临床路径偏离叙事生成器 - 检测偏离并生成解释性叙事",
    add_completion=False,
)

console = Console()


@app.command("detect")
def detect(
    pathway: str = typer.Option(..., "--pathway", "-p", help="临床路径文件路径 (XML/JSON/TXT)", exists=True),
    patient: str = typer.Option(..., "--patient", "-i", help="患者数据文件路径 (CSV/JSON)", exists=True),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细输出"),
    markdown: bool = typer.Option(False, "--markdown", "-m", help="导出 Markdown 格式报告到 stdout"),
):
    """
    检测偏离并输出摘要

    检测患者执行项目与临床路径标准之间的偏离，仅输出检测结果不生成叙事。
    """
    try:
        # 加载临床路径
        if verbose:
            console.print(f"[dim]加载临床路径: {pathway}[/dim]")
        pathway_obj = parse_pathway(pathway)

        # 加载患者数据
        if verbose:
            console.print(f"[dim]加载患者数据: {patient}[/dim]")
        patients = load_patients(patient)

        # 显示批量处理进度
        reporter = ConsoleReporter(console)
        reporter.print_detection_progress(patients, pathway_obj.name)

        # 检测偏离
        detector = DeviationDetector(pathway_obj)
        reports = detector.detect_batch(patients)

        # Markdown 格式输出
        if markdown:
            md_content = reporter.print_markdown(reports)
            console.print(md_content)
        else:
            # 输出结果
            reporter.print_detection_summary(reports, verbose=verbose)

    except Exception as e:
        console.print(f"[red]错误: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command("narrate")
def narrate(
    pathway: str = typer.Option(..., "--pathway", "-p", help="临床路径文件路径 (XML/JSON/TXT)", exists=True),
    patient: str = typer.Option(..., "--patient", "-i", help="患者数据文件路径 (CSV/JSON)", exists=True),
    llm_provider: str = typer.Option("auto", "--llm-provider", "-l", help="LLM Provider: openai/claude/auto/mock"),
    mock: bool = typer.Option(False, "--mock", help="使用模拟模式（无需 API key）"),
    no_llm: bool = typer.Option(False, "--no-llm", help="仅使用规则引擎，无需 API key"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细输出"),
):
    """
    检测偏离并生成叙事报告

    在检测偏离的基础上，使用 LLM 或规则引擎生成偏离的原因、背景、风险评估和建议。
    """
    try:
        # 确定 LLM Provider
        if no_llm or mock:
            provider = LLMProvider.MOCK
        elif llm_provider == "auto":
            provider = None  # 自动检测
        else:
            provider = LLMProvider(llm_provider)

        # 加载临床路径
        if verbose:
            console.print(f"[dim]加载临床路径: {pathway}[/dim]")
        pathway_obj = parse_pathway(pathway)

        # 加载患者数据
        if verbose:
            console.print(f"[dim]加载患者数据: {patient}[/dim]")
        patients = load_patients(patient)

        # 显示批量处理进度
        reporter = ConsoleReporter(console)
        reporter.print_detection_progress(patients, pathway_obj.name)

        # 检测偏离
        detector = DeviationDetector(pathway_obj)
        reports = detector.detect_batch(patients)

        # 生成叙事（带进度条）
        generator = NarrativeGenerator(provider=provider)

        # 输出结果
        if verbose:
            console.print("[dim]生成叙事...[/dim]")
        reporter.print_narrative_summary(reports, generator, verbose=verbose)

    except Exception as e:
        console.print(f"[red]错误: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command("report")
def report(
    pathway: str = typer.Option(..., "--pathway", "-p", help="临床路径文件路径 (XML/JSON/TXT)", exists=True),
    patient: str = typer.Option(..., "--patient", "-i", help="患者数据文件路径 (CSV/JSON)", exists=True),
    output: str = typer.Option("report.html", "--output", "-o", help="输出 HTML 报告路径"),
    llm_provider: str = typer.Option("auto", "--llm-provider", "-l", help="LLM Provider: openai/claude/auto/mock"),
    mock: bool = typer.Option(False, "--mock", help="使用模拟模式（无需 API key）"),
    no_llm: bool = typer.Option(False, "--no-llm", help="仅使用规则引擎，无需 API key"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细输出"),
):
    """
    生成 HTML 完整报告

    生成包含偏离摘要、叙事内容、风险等级可视化的完整 HTML 报告。
    """
    try:
        # 确定 LLM Provider
        if no_llm or mock:
            provider = LLMProvider.MOCK
        elif llm_provider == "auto":
            provider = None  # 自动检测
        else:
            provider = LLMProvider(llm_provider)

        # 加载临床路径
        if verbose:
            console.print(f"[dim]加载临床路径: {pathway}[/dim]")
        pathway_obj = parse_pathway(pathway)

        # 加载患者数据
        if verbose:
            console.print(f"[dim]加载患者数据: {patient}[/dim]")
        patients = load_patients(patient)

        # 检测偏离
        if verbose:
            console.print("[dim]检测偏离...[/dim]")
        detector = DeviationDetector(pathway_obj)
        reports = detector.detect_batch(patients)

        # 生成叙事
        if verbose:
            console.print("[dim]生成叙事...[/dim]")
        generator = NarrativeGenerator(provider=provider)
        all_narratives: list[tuple] = []

        for report_item in reports:
            narratives = generator.generate_batch(report_item.deviations, report_item)
            all_narratives.append((report_item, narratives))

        # 生成 HTML 报告
        if verbose:
            console.print(f"[dim]生成 HTML 报告: {output}[/dim]")

        output_path = Path(output)
        html_reporter = HTMLReporter(output_path)
        html_reporter.generate(all_narratives)

        console.print(f"[green]报告已生成: {output_path.absolute()}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.callback()
def main():
    """
    临床路径偏离叙事生成器

    检测患者诊疗数据与临床路径标准之间的偏离，
    并生成结构化的原因、背景、风险评估和建議叙事。
    """
    pass


if __name__ == "__main__":
    app()