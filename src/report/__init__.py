"""报告生成模块 - CLI 摘要和 HTML 报告输出"""
from .console import ConsoleReporter
from .html import HTMLReporter

__all__ = ["ConsoleReporter", "HTMLReporter"]