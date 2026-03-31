"""
CLI 摘要输出格式化
使用 Rich 库实现富文本 CLI 输出，包含颜色、表格、进度条
"""
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from ..data.models import DeviationReport, Severity, DeviationType
from ..llm.narrator import NarrativeGenerator, NarrativeOutput


class ConsoleReporter:
    """CLI 控制台报告输出"""

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()

    def print_detection_summary(self, reports: list[DeviationReport], verbose: bool = False):
        """打印偏离检测摘要"""
        if not reports:
            self.console.print("[yellow]未检测到患者数据[/yellow]")
            return

        # 统计概览
        total_patients = len(reports)
        patients_with_deviation = sum(1 for r in reports if r.total_deviations > 0)
        total_deviations = sum(r.total_deviations for r in reports)

        # 创建概览表格
        overview_table = Table(title="检测概览", show_header=False, box=None)
        overview_table.add_column("指标", style="cyan")
        overview_table.add_column("数值", style="white")

        overview_table.add_row("总患者数", str(total_patients))
        overview_table.add_row("有偏离患者数", str(patients_with_deviation))
        overview_table.add_row("总偏离数", str(total_deviations))

        self.console.print(overview_table)
        self.console.print()

        # 遍历每个患者的报告
        for report in reports:
            self._print_patient_deviations(report, verbose=verbose)

    def _print_patient_deviations(self, report: DeviationReport, verbose: bool = False):
        """打印单个患者的偏离详情"""
        patient = report.patient

        # 患者信息头部
        patient_info = f"[bold]{patient.patient_id}[/bold]"
        if patient.name:
            patient_info += f" ({patient.name})"
        patient_info += f" | 诊断: {', '.join(patient.diagnosis[:2])}"
        if patient.age:
            patient_info += f" | {patient.age}岁"

        if report.total_deviations == 0:
            self.console.print(Panel(
                "[green]✓ 无偏离[/green]",
                title=patient_info,
                border_style="green",
            ))
            self.console.print()
            return

        # 风险统计
        risk_stats = ""
        if report.high_severity_count > 0:
            risk_stats += f" [red]高:{report.high_severity_count}[/red]"
        if report.medium_severity_count > 0:
            risk_stats += f" [yellow]中:{report.medium_severity_count}[/yellow]"
        if report.low_severity_count > 0:
            risk_stats += f" [blue]低:{report.low_severity_count}[/blue]"

        self.console.print(Panel(
            f"偏离数: [bold]{report.total_deviations}[/bold]{risk_stats}",
            title=patient_info,
            border_style="red",
        ))

        # 偏离详情表格
        if verbose:
            dev_table = Table(show_header=True, header_style="bold magenta")
            dev_table.add_column("类型", width=12)
            dev_table.add_column("描述", width=50)
            dev_table.add_column("时机", width=8)
            dev_table.add_column("风险", width=8)

            for dev in report.deviations:
                dev_type = self._format_deviation_type(dev.deviation_type)
                severity_color = self._get_severity_color(dev.severity)
                dev_table.add_row(
                    dev_type,
                    dev.description[:48] + "..." if len(dev.description) > 48 else dev.description,
                    f"第{dev.timing}天",
                    f"[{severity_color}]{dev.severity.value}[/{severity_color}]" if hasattr(dev.severity, 'value') else str(dev.severity),
                )

            self.console.print(dev_table)

        self.console.print()

    def print_narrative_summary(
        self,
        reports: list[DeviationReport],
        generator: NarrativeGenerator,
        verbose: bool = False
    ):
        """打印带叙事的偏离摘要"""
        if not reports:
            self.console.print("[yellow]未检测到患者数据[/yellow]")
            return

        # 统计概览
        total_patients = len(reports)
        patients_with_deviation = sum(1 for r in reports if r.total_deviations > 0)
        total_deviations = sum(r.total_deviations for r in reports)

        # 生成所有叙事
        all_narratives = []
        for report in reports:
            narratives = generator.generate_batch(report.deviations, report)
            all_narratives.append((report, narratives))

        # 创建概览表格
        overview_table = Table(title="检测与叙事概览", show_header=False, box=None)
        overview_table.add_column("指标", style="cyan")
        overview_table.add_column("数值", style="white")

        overview_table.add_row("总患者数", str(total_patients))
        overview_table.add_row("有偏离患者数", str(patients_with_deviation))
        overview_table.add_row("总偏离数", str(total_deviations))
        overview_table.add_row("LLM Provider", generator._provider.get_provider_name())

        self.console.print(overview_table)
        self.console.print()

        # 遍历每个患者的报告和叙事
        for report, narratives in all_narratives:
            self._print_patient_narratives(report, narratives, verbose=verbose)

    def _print_patient_narratives(
        self,
        report: DeviationReport,
        narratives: list[NarrativeOutput],
        verbose: bool = False
    ):
        """打印单个患者的偏离叙事"""
        patient = report.patient

        # 患者信息头部
        patient_info = f"[bold]{patient.patient_id}[/bold]"
        if patient.name:
            patient_info += f" ({patient.name})"
        patient_info += f" | 诊断: {', '.join(patient.diagnosis[:2])}"

        if report.total_deviations == 0:
            self.console.print(Panel(
                "[green]✓ 无偏离[/green]",
                title=patient_info,
                border_style="green",
            ))
            self.console.print()
            return

        # 风险统计
        risk_stats = ""
        if report.high_severity_count > 0:
            risk_stats += f" [red]高:{report.high_severity_count}[/red]"
        if report.medium_severity_count > 0:
            risk_stats += f" [yellow]中:{report.medium_severity_count}[/yellow]"
        if report.low_severity_count > 0:
            risk_stats += f" [blue]低:{report.low_severity_count}[/blue]"

        self.console.print(Panel(
            f"偏离数: [bold]{report.total_deviations}[/bold]{risk_stats}",
            title=patient_info,
            border_style="red",
        ))

        # 遍历每个偏离的叙事
        for deviation, narrative in zip(report.deviations, narratives):
            self._print_single_narrative(deviation, narrative, verbose=verbose)

        self.console.print()

    def _print_single_narrative(self, deviation, narrative: NarrativeOutput, verbose: bool = False):
        """打印单个偏离的叙事"""
        severity_color = self._get_severity_color(deviation.severity)
        severity_label = f"[{severity_color}]{deviation.severity.value}[/{severity_color}]" if hasattr(deviation.severity, 'value') else str(deviation.severity)

        dev_type = self._format_deviation_type(deviation.deviation_type)

        # 构建叙事面板
        narrative_text = f"""[bold]偏离类型:[/bold] {dev_type} | {severity_label}
[bold]描述:[/bold] {deviation.description}

[bold]可能原因:[/bold] {narrative.reason}

[bold]背景说明:[/bold] {narrative.background}

[bold]风险评估:[/bold] {narrative.risk_level}

[bold]建议措施:[/bold] {narrative.suggestion}"""

        if narrative.is_fallback:
            narrative_text += f"\n\n[dim](由规则引擎生成，非 LLM 输出)[/dim]"

        border_color = "red" if deviation.severity == Severity.HIGH else ("yellow" if deviation.severity == Severity.MEDIUM else "blue")
        self.console.print(Panel(
            narrative_text,
            title=f"偏离 #{deviation.deviation_id[:8]}",
            border_style=border_color,
            width=100,
        ))

    def _format_deviation_type(self, dev_type) -> str:
        """格式化偏离类型显示"""
        type_map = {
            DeviationType.MISSING: "[red]遗漏[/red]",
            DeviationType.EXTRA: "[yellow]额外[/yellow]",
            DeviationType.WRONG_ORDER: "[magenta]顺序错误[/magenta]",
            DeviationType.WRONG_TIMING: "[cyan]时机错误[/cyan]",
            DeviationType.WRONG_DURATION: "[blue]时长错误[/blue]",
        }
        if hasattr(dev_type, 'value'):
            return type_map.get(dev_type, str(dev_type.value))
        return str(dev_type)

    def _get_severity_color(self, severity) -> str:
        """获取风险等级对应的颜色"""
        color_map = {
            Severity.HIGH: "red",
            Severity.MEDIUM: "yellow",
            Severity.LOW: "blue",
            Severity.INFO: "cyan",
        }
        if hasattr(severity, 'value'):
            return color_map.get(severity, "white")
        return "white"

    def print_markdown(self, reports: list[DeviationReport], narratives: Optional[list] = None):
        """导出 Markdown 格式报告"""
        lines = ["# 临床路径偏离检测报告\n"]

        for report in reports:
            patient = report.patient
            lines.append(f"\n## 患者: {patient.patient_id}")
            if patient.name:
                lines.append(f"姓名: {patient.name}")
            lines.append(f"诊断: {', '.join(patient.diagnosis)}")
            lines.append(f"\n偏离数: {report.total_deviations}")
            lines.append(f"- 高风险: {report.high_severity_count}")
            lines.append(f"- 中风险: {report.medium_severity_count}")
            lines.append(f"- 低风险: {report.low_severity_count}")

            if report.deviations:
                lines.append("\n### 偏离详情\n")
                lines.append("| 类型 | 描述 | 时机 | 风险 |")
                lines.append("|------|------|------|------|")
                for dev in report.deviations:
                    lines.append(f"| {dev.deviation_type.value} | {dev.description} | 第{dev.timing}天 | {dev.severity.value} |")

        return "\n".join(lines)

    def print_batch_progress(self, items: list, description: str = "处理中"):
        """创建进度条上下文管理器，用于批量处理显示

        用法:
            reporter = ConsoleReporter(console)
            with reporter.print_batch_progress(patients, "检测偏离"):
                # 执行批量处理
                pass
        """
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=self.console,
        )

    def print_detection_progress(self, patients: list, pathway_name: str):
        """打印批量检测进度（用于 narrate/report 命令）

        Args:
            patients: 患者列表
            pathway_name: 路径名称
        """
        self.console.print(Panel(
            f"[bold]临床路径:[/bold] {pathway_name}\n"
            f"[bold]患者数:[/bold] {len(patients)}",
            title="批量检测",
            border_style="cyan",
        ))
