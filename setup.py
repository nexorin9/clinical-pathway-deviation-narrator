"""
临床路径偏离叙事生成器 - setup.py
安装后可通过 cpdn 全局命令使用
"""
from setuptools import setup, find_packages
from pathlib import Path

# 读取 README
readme_file = Path(__file__).parent / "README.md"
long_description = ""
if readme_file.exists():
    long_description = readme_file.read_text(encoding="utf-8")

setup(
    name="clinical-pathway-deviation-narrator",
    version="0.1.0",
    author="Clinical Pathway Team",
    author_email="",
    description="临床路径偏离叙事生成器 - 检测偏离并生成解释性叙事",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="",
    packages=["clinical_pathway_narrator", "clinical_pathway_narrator.cli", "clinical_pathway_narrator.data", "clinical_pathway_narrator.engine", "clinical_pathway_narrator.llm", "clinical_pathway_narrator.report"],
    include_package_data=True,
    python_requires=">=3.10",
    install_requires=[
        "openai>=1.0.0",
        "rich>=13.0.0",
        "typer>=0.9.0",
        "pydantic>=2.0.0",
        "httpx>=0.24.0",
        "python-dotenv>=1.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "cpdn=clinical_pathway_narrator.cli.main:app",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Healthcare Industry",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    keywords="clinical-pathway healthcare deviation narrative",
)