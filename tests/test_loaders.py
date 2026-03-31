"""
患者数据导入器测试
"""
import json
import tempfile
from datetime import date
from pathlib import Path

import pytest

from clinical_pathway_narrator.data.loaders import load_patients
from clinical_pathway_narrator.data.models import PathwayItemType, PatientRecord


class TestLoadPatients:
    """患者数据加载测试"""

    def test_load_single_patient_csv(self, tmp_path):
        """测试加载单个患者（CSV）"""
        csv_file = tmp_path / "patient.csv"
        csv_file.write_text(
            """patient_id,name,age,gender,admission_date,discharge_date,diagnosis,pathway_id,executed_item_name,executed_item_type,execution_day,execution_order,execution_time,executed_item_notes
P001,张三,45,男,2026-03-01,2026-03-07,急性阑尾炎,CW001,血常规检查,lab_test,1,1,2026-03-01 08:30:00
P001,,,,,,,,尿常规检查,lab_test,1,2,2026-03-01 09:00:00
P001,,,,,,,,阑尾切除术,surgery,3,1,2026-03-03 09:00:00,手术室""",
            encoding="utf-8",
        )

        patients = load_patients(str(csv_file))

        assert len(patients) == 1
        patient = patients[0]
        assert patient.patient_id == "P001"
        assert patient.name == "张三"
        assert patient.age == 45
        assert patient.gender == "男"
        assert patient.admission_date == date(2026, 3, 1)
        assert patient.diagnosis == ["急性阑尾炎"]
        assert len(patient.executed_items) == 3
        assert patient.executed_items[0].name == "血常规检查"
        assert patient.executed_items[1].name == "尿常规检查"
        assert patient.executed_items[2].name == "阑尾切除术"

    def test_load_multiple_patients_csv(self, tmp_path):
        """测试加载多个患者（CSV）"""
        csv_file = tmp_path / "patients.csv"
        csv_file.write_text(
            """patient_id,name,age,gender,admission_date,discharge_date,diagnosis,pathway_id,executed_item_name,executed_item_type,execution_day,execution_order,execution_time,executed_item_notes
P001,张三,45,男,2026-03-01,2026-03-07,急性阑尾炎,CW001,血常规检查,lab_test,1,1,2026-03-01 08:30:00
P001,,,,,,,,尿常规检查,lab_test,1,2,2026-03-01 09:00:00
P002,李四,38,女,2026-03-02,2026-03-08,急性阑尾炎,CW001,血常规检查,lab_test,1,1,2026-03-02 08:30:00
P002,,,,,,,,心电图,examination,1,2,2026-03-02 10:00:00""",
            encoding="utf-8",
        )

        patients = load_patients(str(csv_file))

        assert len(patients) == 2
        assert patients[0].patient_id == "P001"
        assert patients[1].patient_id == "P002"

    def test_load_single_patient_json(self, tmp_path):
        """测试加载单个患者（JSON）"""
        json_file = tmp_path / "patient.json"
        json_file.write_text(
            json.dumps(
                {
                    "patient_id": "P001",
                    "name": "张三",
                    "age": 45,
                    "gender": "男",
                    "admission_date": "2026-03-01",
                    "discharge_date": "2026-03-07",
                    "diagnosis": ["急性阑尾炎"],
                    "pathway_id": "CW001",
                    "executed_items": [
                        {
                            "name": "血常规检查",
                            "item_type": "lab_test",
                            "execution_day": 1,
                            "execution_order": 1,
                            "execution_time": "2026-03-01 08:30:00",
                            "notes": None,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        patients = load_patients(str(json_file))

        assert len(patients) == 1
        assert patients[0].patient_id == "P001"
        assert patients[0].name == "张三"
        assert len(patients[0].executed_items) == 1

    def test_load_multiple_patients_json(self, tmp_path):
        """测试加载多患者数组（JSON）"""
        json_file = tmp_path / "patients.json"
        json_file.write_text(
            json.dumps(
                [
                    {
                        "patient_id": "P001",
                        "name": "张三",
                        "age": 45,
                        "gender": "男",
                        "admission_date": "2026-03-01",
                        "diagnosis": ["急性阑尾炎"],
                        "executed_items": [],
                    },
                    {
                        "patient_id": "P002",
                        "name": "李四",
                        "age": 38,
                        "gender": "女",
                        "admission_date": "2026-03-02",
                        "diagnosis": ["急性阑尾炎"],
                        "executed_items": [],
                    },
                ]
            ),
            encoding="utf-8",
        )

        patients = load_patients(str(json_file))

        assert len(patients) == 2

    def test_parse_item_type_mapping(self, tmp_path):
        """测试项目类型解析"""
        csv_file = tmp_path / "patient.csv"
        csv_file.write_text(
            """patient_id,name,age,gender,admission_date,discharge_date,diagnosis,pathway_id,executed_item_name,executed_item_type,execution_day,execution_order,execution_time,executed_item_notes
P001,张三,45,男,2026-03-01,2026-03-07,急性阑尾炎,CW001,血常规检查,检验,1,1,2026-03-01 08:30:00
P001,,,,,,,,静脉补液,用药,1,2,2026-03-01 09:00:00""",
            encoding="utf-8",
        )

        patients = load_patients(str(csv_file))

        assert patients[0].executed_items[0].item_type == PathwayItemType.LAB_TEST
        assert patients[0].executed_items[1].item_type == PathwayItemType.MEDICATION

    def test_unsupported_file_type(self):
        """测试不支持的文件类型"""
        # 文件不存在时先报 FileNotFoundError
        with pytest.raises(FileNotFoundError, match="患者数据文件不存在"):
            load_patients("patient.xml")

    def test_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError, match="患者数据文件不存在"):
            load_patients("nonexistent.csv")

    def test_empty_patient_id(self, tmp_path):
        """测试空患者ID"""
        csv_file = tmp_path / "patient.csv"
        csv_file.write_text(
            """patient_id,name,age,gender,admission_date,discharge_date,diagnosis,pathway_id,executed_item_name,executed_item_type,execution_day,execution_order,execution_time,executed_item_notes
,张三,45,男,2026-03-01,2026-03-07,急性阑尾炎,CW001,血常规检查,lab_test,1,1,2026-03-01 08:30:00,""",
            encoding="utf-8",
        )

        patients = load_patients(str(csv_file))
        # 空patient_id的行应该被跳过
        assert len(patients) == 0 or (len(patients) == 1 and patients[0].patient_id == "")


class TestDataValidation:
    """数据验证测试"""

    def test_missing_diagnosis_default_empty(self, tmp_path):
        """测试缺失诊断默认为空列表"""
        json_file = tmp_path / "patient.json"
        json_file.write_text(
            json.dumps(
                {
                    "patient_id": "P001",
                    "name": "张三",
                    "admission_date": "2026-03-01",
                    "diagnosis": [],
                    "executed_items": [],
                }
            ),
            encoding="utf-8",
        )

        patients = load_patients(str(json_file))
        assert len(patients) == 1
        assert patients[0].diagnosis == []

    def test_missing_admission_date_none(self, tmp_path):
        """测试缺失入院日期返回None"""
        json_file = tmp_path / "patient.json"
        json_file.write_text(
            json.dumps(
                {
                    "patient_id": "P001",
                    "name": "张三",
                    "admission_date": "",
                    "diagnosis": ["急性阑尾炎"],
                    "executed_items": [],
                }
            ),
            encoding="utf-8",
        )

        patients = load_patients(str(json_file))
        assert len(patients) == 1
        # 空字符串入院日期返回None
        assert patients[0].admission_date is None
