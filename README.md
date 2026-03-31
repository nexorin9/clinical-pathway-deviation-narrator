# 临床路径偏离叙事生成器

## 项目概述

临床路径偏离叙事生成器（Clinical Pathway Deviation Narrator）是一款面向医院质控部门的工具软件。输入患者诊疗数据和临床路径标准文本，自动检测偏离并用 LLM 生成"偏离叙事"（原因分析、背景描述、风险评估），帮助质控人员过滤噪音、聚焦真正需要干预的偏离，变规则报警为可解释的叙事建议。

## 核心功能

- **临床路径解析**：支持 XML、JSON、文本三种格式的临床路径文件解析
- **患者数据导入**：支持 CSV、JSON 格式的患者诊疗记录导入
- **偏离检测**：自动检测遗漏项目、额外项目、顺序错误、时机错误四类偏离
- **LLM 叙事生成**：调用 OpenAI GPT 或 Claude 系列模型，为每条偏离生成结构化叙事
- **规则引擎兜底**：LLM 不可用时，自动降级到规则引擎提供基础解释
- **多格式输出**：支持 CLI 摘要、HTML 报告、Markdown 导出
- **Mock 模式**：无需 API Key 即可演示完整流程

## 技术架构

```
clinical-pathway-deviation-narrator/
├── src/
│   ├── data/          # 数据模型与解析器
│   ├── engine/        # 偏离检测引擎
│   ├── llm/           # LLM 叙事生成
│   ├── cli/           # 命令行入口
│   └── report/        # 报告生成
├── data/              # 示例数据
├── prompts/           # Prompt 模板
└── tests/             # 单元测试
```

## 安装

```bash
pip install -e .
```

## 配置

在项目根目录创建 `.env` 文件：

```bash
# OpenAI 配置
OPENAI_API_KEY=sk-xxxx

# Anthropic 配置（二选一）
ANTHROPIC_API_KEY=sk-ant-xxxx

# LLM Provider 设置
LLM_PROVIDER=openai  # 或 claude
LLM_MODEL=gpt-4o-mini  # 或 claude-sonnet-4-20250514
```

或直接使用 Mock 模式（无需配置）：

```bash
cpdn --mock ...
```

## 使用方法

### 检测偏离（仅检测，不生成叙事）

```bash
cpdn detect --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv
```

### 生成叙事报告（调用 LLM）

```bash
cpdn narrate --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --llm-provider openai
```

### 生成 HTML 报告

```bash
cpdn report --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --output report.html --mock
```

### 使用 Mock 模式（无需 API Key）

```bash
cpdn detect --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --mock
```

## 示例输出

### CLI 摘要输出

```
========================================
  临床路径偏离检测报告
========================================
患者: P001  诊断: 急性阑尾炎
路径: 急性阑尾炎临床路径（标准版）

偏离检测结果:
+------------+------------------------+------------+--------+
| 偏离项目   | 类型       | 时机        | 严重程度   |
+------------+------------+-------------+------------+
| 腹部CT     | 遗漏项目   | Day 1       | 高        |
| 抗生素     | 时机错误   | Day 2-3     | 中        |
+------------+------------+-------------+------------+

偏离叙事 (Mock 模式):
[腹部CT 遗漏]
原因: 可能因患者症状不典型或急诊优先处理腹痛而未及时安排
背景: 患者入院时白细胞计数轻度升高，腹痛症状在6小时后加剧
风险等级: 中
建议: 补充CT检查，明确阑尾炎症程度，排除穿孔可能

[抗生素时机错误]
原因: 皮试结果等待或患者进食后延迟给药
背景: 实际给药时间晚于路径规定24小时
风险等级: 低
建议: 记录延迟原因，评估是否影响整体治疗效果
```

### HTML 报告

HTML 报告是面向质控人员和科主任的最终交付物，包含以下内容：

- **报告头部**：项目名称、生成时间
- **偏离摘要表格**：患者编号、诊断、所属临床路径、偏离数量、整体风险等级
- **详细偏离列表**：每条偏离包含：
  - 偏离项目名称、类型（遗漏/额外/顺序错误/时机错误）、发生时机
  - **偏离叙事**：
    - `原因`：偏离产生的可能原因分析
    - `背景`：偏离发生时的患者情况和路径上下文
    - `风险等级`：高（红）/ 中（黄）/ 低（绿）
    - `建议`：下一步处理建议，供质控人员参考
- **风险等级颜色编码**：
  - 高风险 = 红色背景 + 粗体
  - 中风险 = 黄色背景
  - 低风险 = 绿色背景
- **响应式布局**：支持手机端查看，适合会议演示

**生成 HTML 报告示例**：

```bash
# 使用 Mock 模式（无需 API Key）
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --mock

# 使用 OpenAI 生成叙事
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --llm-provider openai

# 使用 Claude 生成叙事
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --llm-provider claude
```

## 数据格式

### 临床路径 XML 格式

```xml
<?xml version="1.0" encoding="UTF-8"?>
<clinical_pathway>
    <diagnosis>急性阑尾炎</diagnosis>
    <inclusion_criteria>
        <item>年龄18-70岁</item>
        <item>右下腹疼痛伴发热</item>
    </inclusion_criteria>
    <pathway_items>
        <item>
            <name>血常规</name>
            <type>检查</type>
            <timing>Day 1</timing>
            <duration>1h</duration>
        </item>
        <item>
            <name>腹部CT</name>
            <type>检查</type>
            <timing>Day 1-2</timing>
            <duration>2h</duration>
        </item>
    </pathway_items>
    <exclusion_criteria>
        <item>妊娠</item>
        <item>肿瘤</item>
    </exclusion_criteria>
</clinical_pathway>
```

### 患者数据 CSV 格式

```csv
patient_id,admission_date,diagnosis,procedure_code,procedure_name,execution_date,timing_phase
P001,2024-01-15,急性阑尾炎,CBC001,血常规,2024-01-15,Day 1
P001,2024-01-15,急性阑尾炎,CT001,腹部CT,2024-01-16,Day 2
```

## 开发

### 运行测试

```bash
pytest tests/ -v
```

### 使用 Docker（可选）

```bash
docker build -t cpdn .
docker run --rm -v $(pwd)/data:/app/data cpdn detect --pathway /app/data/pathways/acute-appenditis.xml --patient /app/data/patients/patient-major-deviation.csv --mock
```

## 适用场景

- 医院质控部门日常监测
- 临床路径执行情况分析
- 医疗质量改进项目数据支持
- 等级评审、飞检自查辅助

## 注意事项

- 本工具生成的偏离叙事仅供参考，实际临床决策需由专业医师判断
- LLM 生成内容可能存在幻觉，请结合实际情况审慎使用
- 请确保患者数据已脱敏后再使用本工具

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
