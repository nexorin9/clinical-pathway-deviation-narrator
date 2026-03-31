"""
HTML 报告生成器
生成可读的 HTML 报告，包含偏离摘要、叙事内容、风险等级可视化
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from ..data.models import DeviationReport, Severity, DeviationType
from ..llm.narrator import NarrativeOutput


class HTMLReporter:
    """HTML 报告生成器"""

    # 内联 CSS 样式
    CSS_STYLES = """
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            padding: 30px;
        }
        .header {
            border-bottom: 3px solid #2c3e50;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }
        .header h1 {
            color: #2c3e50;
            font-size: 28px;
            margin-bottom: 10px;
        }
        .header .meta {
            color: #666;
            font-size: 14px;
        }
        .overview {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }
        .stat-card.danger {
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        }
        .stat-card.warning {
            background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%);
            color: #333;
        }
        .stat-card.success {
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        }
        .stat-card .number {
            font-size: 36px;
            font-weight: bold;
        }
        .stat-card .label {
            font-size: 14px;
            opacity: 0.9;
        }
        .patient-section {
            margin-bottom: 30px;
            border: 1px solid #ddd;
            border-radius: 8px;
            overflow: hidden;
        }
        .patient-header {
            background: #2c3e50;
            color: white;
            padding: 15px 20px;
        }
        .patient-header h2 {
            font-size: 18px;
            margin-bottom: 5px;
        }
        .patient-header .info {
            font-size: 13px;
            opacity: 0.8;
        }
        .no-deviation {
            padding: 30px;
            text-align: center;
            color: #27ae60;
            font-size: 18px;
        }
        .deviation-list {
            padding: 20px;
        }
        .deviation-item {
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            margin-bottom: 15px;
            overflow: hidden;
        }
        .deviation-header {
            padding: 12px 15px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .deviation-header.missing { background: #ffebee; }
        .deviation-header.extra { background: #fff3e0; }
        .deviation-header.wrong_order { background: #f3e5f5; }
        .deviation-header.wrong_timing { background: #e3f2fd; }
        .deviation-header.wrong_duration { background: #e8f5e9; }

        .severity-badge {
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
            text-transform: uppercase;
        }
        .severity-badge.high { background: #e53935; color: white; }
        .severity-badge.medium { background: #fb8c00; color: white; }
        .severity-badge.low { background: #1e88e5; color: white; }
        .severity-badge.info { background: #00acc1; color: white; }

        .deviation-content {
            padding: 15px;
        }
        .deviation-content h4 {
            color: #2c3e50;
            margin-bottom: 10px;
            font-size: 15px;
        }
        .narrative-section {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 4px;
            margin-top: 10px;
        }
        .narrative-row {
            margin-bottom: 12px;
        }
        .narrative-row .label {
            font-weight: bold;
            color: #555;
            font-size: 13px;
            margin-bottom: 3px;
        }
        .narrative-row .value {
            color: #333;
            font-size: 14px;
        }
        .fallback-note {
            background: #fff3cd;
            border: 1px solid #ffc107;
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 12px;
            color: #856404;
            margin-top: 10px;
        }
        .footer {
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            text-align: center;
            color: #666;
            font-size: 13px;
        }
        @media (max-width: 768px) {
            body { padding: 10px; }
            .container { padding: 15px; }
            .overview { grid-template-columns: 1fr 1fr; }
            .header h1 { font-size: 22px; }
        }
    </style>
    """

    def __init__(self, output_path: Path):
        self.output_path = output_path

    def generate(self, reports_with_narratives: list[tuple]):
        """生成 HTML 报告

        Args:
            reports_with_narratives: list of (DeviationReport, list[NarrativeOutput])
        """
        html_parts = []

        # HTML 头部
        html_parts.append(self._generate_header())

        # 概览统计
        total_patients = len(reports_with_narratives)
        patients_with_deviation = sum(1 for r, _ in reports_with_narratives if r.total_deviations > 0)
        total_deviations = sum(r.total_deviations for r, _ in reports_with_narratives)
        high_count = sum(r.high_severity_count for r, _ in reports_with_narratives)
        medium_count = sum(r.medium_severity_count for r, _ in reports_with_narratives)
        low_count = sum(r.low_severity_count for r, _ in reports_with_narratives)

        html_parts.append(self._generate_overview(
            total_patients, patients_with_deviation, total_deviations,
            high_count, medium_count, low_count
        ))

        # 患者偏离详情
        for report, narratives in reports_with_narratives:
            html_parts.append(self._generate_patient_section(report, narratives))

        # 页脚
        html_parts.append(self._generate_footer())

        # 写入文件
        html_content = "\n".join(html_parts)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def _generate_header(self) -> str:
        """生成 HTML 头部"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>临床路径偏离检测报告</title>
    {self.CSS_STYLES}
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📋 临床路径偏离检测报告</h1>
            <div class="meta">生成时间: {now}</div>
        </div>
"""

    def _generate_overview(
        self,
        total_patients: int,
        patients_with_deviation: int,
        total_deviations: int,
        high_count: int,
        medium_count: int,
        low_count: int
    ) -> str:
        """生成概览统计区域"""
        return f"""
        <div class="overview">
            <div class="stat-card">
                <div class="number">{total_patients}</div>
                <div class="label">总患者数</div>
            </div>
            <div class="stat-card danger">
                <div class="number">{patients_with_deviation}</div>
                <div class="label">有偏离患者</div>
            </div>
            <div class="stat-card warning">
                <div class="number">{total_deviations}</div>
                <div class="label">总偏离数</div>
            </div>
            <div class="stat-card success">
                <div class="number">{high_count}</div>
                <div class="label">高风险</div>
            </div>
            <div class="stat-card">
                <div class="number">{medium_count}</div>
                <div class="label">中风险</div>
            </div>
            <div class="stat-card">
                <div class="number">{low_count}</div>
                <div class="label">低风险</div>
            </div>
        </div>
"""

    def _generate_patient_section(self, report: DeviationReport, narratives: list[NarrativeOutput]) -> str:
        """生成单个患者的偏离报告"""
        patient = report.patient

        # 患者头部信息
        patient_info = f"{patient.patient_id}"
        if patient.name:
            patient_info += f" ({patient.name})"

        diagnosis = ", ".join(patient.diagnosis[:3]) if patient.diagnosis else "未指定"
        meta = f"诊断: {diagnosis}"
        if patient.age:
            meta += f" | {patient.age}岁"
        if patient.gender:
            meta += f" | {patient.gender}"

        # 如果没有偏离
        if report.total_deviations == 0:
            return f"""
        <div class="patient-section">
            <div class="patient-header">
                <h2>👤 {patient_info}</h2>
                <div class="info">{meta}</div>
            </div>
            <div class="no-deviation">✓ 该患者无偏离，符合临床路径标准</div>
        </div>
"""

        # 生成偏离列表
        deviation_items = []
        for deviation, narrative in zip(report.deviations, narratives):
            deviation_items.append(self._generate_deviation_item(deviation, narrative))

        deviations_html = "\n".join(deviation_items)

        return f"""
        <div class="patient-section">
            <div class="patient-header">
                <h2>👤 {patient_info}</h2>
                <div class="info">{meta} | 偏离数: {report.total_deviations} (高:{report.high_severity_count} 中:{report.medium_severity_count} 低:{report.low_severity_count})</div>
            </div>
            <div class="deviation-list">
                {deviations_html}
            </div>
        </div>
"""

    def _generate_deviation_item(self, deviation, narrative: NarrativeOutput) -> str:
        """生成单个偏离项的 HTML"""
        dev_type = self._get_deviation_type_class(deviation.deviation_type)
        dev_type_name = self._get_deviation_type_name(deviation.deviation_type)
        severity_class = self._get_severity_class(deviation.severity)
        severity_name = deviation.severity.value if hasattr(deviation.severity, 'value') else str(deviation.severity)

        # 叙事内容
        narrative_html = f"""
            <div class="narrative-section">
                <div class="narrative-row">
                    <div class="label">💡 可能原因</div>
                    <div class="value">{narrative.reason}</div>
                </div>
                <div class="narrative-row">
                    <div class="label">📖 背景说明</div>
                    <div class="value">{narrative.background}</div>
                </div>
                <div class="narrative-row">
                    <div class="label">⚠️ 风险评估</div>
                    <div class="value">{narrative.risk_level}</div>
                </div>
                <div class="narrative-row">
                    <div class="label">✅ 建议措施</div>
                    <div class="value">{narrative.suggestion}</div>
                </div>
                {'''<div class="fallback-note">⚡ 由规则引擎生成（非 LLM 输出）</div>''' if narrative.is_fallback else ''}
            </div>
"""

        return f"""
            <div class="deviation-item">
                <div class="deviation-header {dev_type}">
                    <span><strong>{dev_type_name}</strong> - {deviation.description[:60]}{'...' if len(deviation.description) > 60 else ''}</span>
                    <span class="severity-badge {severity_class}">{severity_name}</span>
                </div>
                <div class="deviation-content">
                    <h4>📋 偏离详情</h4>
                    <div class="narrative-row">
                        <div class="label">时机</div>
                        <div class="value">第 {deviation.timing} 天</div>
                    </div>
                    {narrative_html}
                </div>
            </div>
"""

    def _get_deviation_type_class(self, dev_type) -> str:
        """获取偏离类型的 CSS 类名"""
        type_map = {
            DeviationType.MISSING: "missing",
            DeviationType.EXTRA: "extra",
            DeviationType.WRONG_ORDER: "wrong_order",
            DeviationType.WRONG_TIMING: "wrong_timing",
            DeviationType.WRONG_DURATION: "wrong_duration",
        }
        if hasattr(dev_type, 'value'):
            return type_map.get(dev_type, "missing")
        return "missing"

    def _get_deviation_type_name(self, dev_type) -> str:
        """获取偏离类型的中文名称"""
        type_map = {
            DeviationType.MISSING: "遗漏项目",
            DeviationType.EXTRA: "额外项目",
            DeviationType.WRONG_ORDER: "顺序错误",
            DeviationType.WRONG_TIMING: "时机错误",
            DeviationType.WRONG_DURATION: "时长错误",
        }
        if hasattr(dev_type, 'value'):
            return type_map.get(dev_type, "未知")
        return "未知"

    def _get_severity_class(self, severity) -> str:
        """获取风险等级的 CSS 类名"""
        severity_map = {
            Severity.HIGH: "high",
            Severity.MEDIUM: "medium",
            Severity.LOW: "low",
            Severity.INFO: "info",
        }
        if hasattr(severity, 'value'):
            return severity_map.get(severity, "info")
        return "info"

    def _generate_footer(self) -> str:
        """生成页脚"""
        return f"""
        <div class="footer">
            <p>由临床路径偏离叙事生成器自动生成 | 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </div>
    </div>
</body>
</html>
"""
