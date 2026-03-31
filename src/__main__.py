"""
临床路径偏离叙事生成器 - 入口脚本
支持 python -m clinical_pathway_narrator 调用
"""
import sys
from pathlib import Path

# 添加 src 目录到 Python 路径
src_path = str(Path(__file__).parent.parent)
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from clinical_pathway_narrator.cli.main import app

if __name__ == "__main__":
    app()