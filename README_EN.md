# Clinical Pathway Deviation Narrator

## Project Overview

The Clinical Pathway Deviation Narrator is a tool for hospital quality control departments. Input patient diagnosis/treatment data and clinical pathway standard text, automatically detect deviations, and use LLM to generate "deviation narratives" (cause analysis, background description, risk assessment) to help quality control staff filter noise and focus on deviations that truly need intervention—transforming rule-based alerts into explainable narrative suggestions.

## Core Features

- **Clinical Pathway Parsing**: Supports XML, JSON, and text format clinical pathway file parsing
- **Patient Data Import**: Supports CSV and JSON format patient medical record import
- **Deviation Detection**: Automatically detects four types of deviations: missing items, extra items, order errors, and timing errors
- **LLM Narrative Generation**: Calls OpenAI GPT or Claude series models to generate structured narratives for each deviation
- **Rule Engine Fallback**: When LLM is unavailable, automatically degrades to rule engine for basic explanations
- **Multi-format Output**: Supports CLI summary, HTML report, and Markdown export
- **Mock Mode**: Complete workflow demonstration without requiring an API Key

## Technical Architecture

```
clinical-pathway-deviation-narrator/
├── src/
│   ├── data/          # Data models and parsers
│   ├── engine/        # Deviation detection engine
│   ├── llm/           # LLM narrative generation
│   ├── cli/           # Command line entry
│   └── report/        # Report generation
├── data/              # Sample data
├── prompts/           # Prompt templates
└── tests/             # Unit tests
```

## Installation

```bash
pip install -e .
```

## Configuration

Create a `.env` file in the project root:

```bash
# OpenAI Configuration
OPENAI_API_KEY=sk-xxxx

# Anthropic Configuration (choose one)
ANTHROPIC_API_KEY=sk-ant-xxxx

# LLM Provider Setting
LLM_PROVIDER=openai  # or claude
LLM_MODEL=gpt-4o-mini  # or claude-sonnet-4-20250514
```

Or use Mock Mode directly (no configuration required):

```bash
cpdn --mock ...
```

## Usage

### Detect Deviations (detection only, no narrative generation)

```bash
cpdn detect --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv
```

### Generate Narrative Report (calls LLM)

```bash
cpdn narrate --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --llm-provider openai
```

### Generate HTML Report

```bash
cpdn report --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --output report.html --mock
```

### Use Mock Mode (no API Key required)

```bash
cpdn detect --pathway data/pathways/acute-appenditis.xml --patient data/patients/patient-major-deviation.csv --mock
```

## Example Output

### CLI Summary Output

```
========================================
  Clinical Pathway Deviation Detection Report
========================================
Patient: P001  Diagnosis: Acute Appendicitis
Pathway: Acute Appendicitis Clinical Pathway (Standard Version)

Deviation Detection Results:
+------------+------------------------+------------+--------+
| Deviation  | Type        | Timing      | Severity |
+------------+-------------+-------------+----------+
| AbdominalCT| Missing Item| Day 1       | High     |
| Antibiotics| Timing Error| Day 2-3     | Medium   |
+------------+-------------+-------------+----------+

Deviation Narrative (Mock Mode):
[AbdominalCT Missing]
Cause: Possibly due to atypical patient symptoms or emergency priority handling of abdominal pain delaying CT arrangement
Background: Patient had mildly elevated white blood cell count at admission, abdominal pain symptoms worsened after 6 hours
Risk Level: Medium
Recommendation: Supplement CT examination to clarify appendicitis severity and rule out perforation possibility

[Antibiotics Timing Error]
Cause: Waiting for skin test results or delayed administration after patient ate
Background: Actual administration time was 24 hours later than pathway规定
Risk Level: Low
Recommendation: Document reason for delay and assess whether it affects overall treatment efficacy
```

### HTML Report

The HTML report is the final deliverable for quality control personnel and department heads, containing:

- **Report Header**: Project name, generation timestamp
- **Deviation Summary Table**: Patient ID, diagnosis, clinical pathway, deviation count, overall risk level
- **Detailed Deviation List**: Each deviation includes:
  - Deviation name, type (missing/extra/order error/timing error), occurrence timing
  - **Deviation Narrative**:
    - `Cause`: Possible cause analysis for deviation occurrence
    - `Background`: Patient condition and pathway context when deviation occurred
    - `Risk Level`: High (red) / Medium (yellow) / Low (green)
    - `Recommendation`: Next step recommendations for quality control personnel reference
- **Risk Level Color Coding**:
  - High risk = red background + bold
  - Medium risk = yellow background
  - Low risk = green background
- **Responsive Layout**: Supports mobile viewing, suitable for meeting presentations

**Generate HTML Report Examples**:

```bash
# Use Mock Mode (no API Key required)
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --mock

# Use OpenAI for narrative generation
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --llm-provider openai

# Use Claude for narrative generation
cpdn report \
  --pathway data/pathways/acute-appenditis.xml \
  --patient data/patients/patient-major-deviation.csv \
  --output output/report.html \
  --llm-provider claude
```

## Data Formats

### Clinical Pathway XML Format

```xml
<?xml version="1.0" encoding="UTF-8"?>
<clinical_pathway>
    <diagnosis>Acute Appendicitis</diagnosis>
    <inclusion_criteria>
        <item>Age 18-70</item>
        <item>Right lower abdominal pain with fever</item>
    </inclusion_criteria>
    <pathway_items>
        <item>
            <name>Blood Routine</name>
            <type>Examination</type>
            <timing>Day 1</timing>
            <duration>1h</duration>
        </item>
        <item>
            <name>Abdominal CT</name>
            <type>Examination</type>
            <timing>Day 1-2</timing>
            <duration>2h</duration>
        </item>
    </pathway_items>
    <exclusion_criteria>
        <item>Pregnancy</item>
        <item>Tumor</item>
    </exclusion_criteria>
</clinical_pathway>
```

### Patient Data CSV Format

```csv
patient_id,admission_date,diagnosis,procedure_code,procedure_name,execution_date,timing_phase
P001,2024-01-15,Acute Appendicitis,CBC001,Blood Routine,2024-01-15,Day 1
P001,2024-01-15,Acute Appendicitis,CT001,AbdominalCT,2024-01-16,Day 2
```

## Development

### Run Tests

```bash
pytest tests/ -v
```

### Using Docker (Optional)

```bash
docker build -t cpdn .
docker run --rm -v $(pwd)/data:/app/data cpdn detect --pathway /app/data/pathways/acute-appenditis.xml --patient /app/data/patients/patient-major-deviation.csv --mock
```

## Applicable Scenarios

- Hospital quality control department daily monitoring
- Clinical pathway execution analysis
- Medical quality improvement project data support
- Grade assessment and spot inspection self-review assistance

## Notes

- Deviation narratives generated by this tool are for reference only; actual clinical decisions must be made by qualified physicians
- LLM-generated content may have hallucinations, please use cautiously combined with actual situations
- Ensure patient data is de-identified before using this tool

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
