# -*- coding: utf-8 -*-
"""답변 시험 화면(/answer-tester) 데이터·답변.

결과통보서 샘플 3건(가상 인물 김가람, 2026-12-03 일반·구강·위암)을 앱 화면처럼 보여 주고,
「검진 항목 알아보기」 질문에 세 가지 답변을 붙인다.
  - local : answer_tester_answers 의 기준 답변(운영 답변 형식, SKIX 호출 없음)
  - skix  : proxy_server 가 DB 설정의 SKIX 키로 A1 에이전트를 부른다. PHR 은 skix_phr()
  - paste : 화면에 붙여 넣은 답변(표시·검사만)
판정기 검사는 eval_v3.code_checks(question, answer, judge_phr()).

records.json 은 샘플(가상 인물·가상 데이터) 결과통보서를 옮긴 것이다. 실제 사람 기록을 넣지 않는다.
"""
import json
import os

import answer_tester_answers as _answers

_DIR = os.path.dirname(os.path.abspath(__file__))
RECORDS_PATH = os.path.join(_DIR, "answer_tester_data", "records.json")

_records = None


def load_records():
    global _records
    if _records is None:
        with open(RECORDS_PATH, encoding="utf-8") as f:
            _records = json.load(f)
    return _records


# 화면 항목 이름 → 판정기 항목 이름(수치 항목만)
_JUDGE_NAME = {"신장": "신장", "체중": "체중", "허리둘레": "허리둘레", "체질량지수": "체질량지수",
               "혈색소": "혈색소", "공복혈당": "공복혈당", "혈청크레아티닌": "혈청크레아티닌",
               "신사구체여과율": "신사구체여과율", "AST": "AST", "ALT": "ALT", "감마지티피": "감마지티피"}
_UNIT = {"신장": "cm", "체중": "kg", "허리둘레": "cm", "체질량지수": "", "혈색소": "g/dL", "공복혈당": "mg/dL",
         "혈청크레아티닌": "mg/dL", "신사구체여과율": "mL/min", "AST": "IU/L", "ALT": "IU/L", "감마지티피": "IU/L"}
_NOT_MEASURED = ["총콜레스테롤", "HDL콜레스테롤", "LDL콜레스테롤", "중성지방"]


def _numeric(rec):
    out = {}
    for tab in rec["general"]["tabs"].values():
        for it in tab:
            name = _JUDGE_NAME.get(it["name"])
            if name and it.get("num") is not None:
                out[name] = it["num"]
    return out


def _texts(rec):
    t = {}
    for tab in rec["general"]["tabs"].values():
        for it in tab:
            if it.get("num") is None and it["value"] not in ("-", ""):
                t[it["name"].split("(")[0].replace("/", "_")] = it["value"]
    return t


def skix_phr(rec=None):
    """A1 에이전트 agent_input_field_to_value['PHR'] 로 보낼 구조.

    phr_case_builder.to_skix_phr 와 같은 키에, 그 함수가 빼는 문자형 결과(text_results)·
    구강 세부·종합소견 원문을 더했다. 실제 플랫폼 transmit 원문과 필드명이 다를 수 있다.
    """
    rec = rec or load_records()
    g = rec["general"]
    d = g["date"]
    vals = _numeric(rec)
    o = rec["oral"]
    return {
        "period": {"from": d[:4], "to": d[:4], "years": 1, "first_checkup": d, "last_checkup": d},
        "measurements": {k: {"unit": _UNIT.get(k, ""), "latest": {"value": v, "date": d},
                             "history": [{"value": v, "date": d}]} for k, v in vals.items()},
        "not_measured": list(_NOT_MEASURED),
        "text_results": {"date": d, **_texts(rec)},
        "general_judgments": [{"date": d, "judgment": g["judgment"],
                               "opinion": g["opinion"], "interview": g["interview"]}],
        "oral_judgments": [{"date": o["date"], "judgment": o["judgment"],
                            "note": o["overall"].replace("\n", " / "),
                            "interpretation": o["interpretation"].replace("\n", " / "),
                            "action": o["action"].replace("\n", " / "), "other": o["other"],
                            "flags": {x["name"]: x["value"] for x in o["teeth"] + o["perio"] + o["interview"]},
                            "habits": o["habits"]}],
        "cancer_screenings": [{"date": c["date"], "exam": c["exam"], "method": c["method"],
                               "judgment": c["judgment"], "findings": c["findings"].replace("\n", " / "),
                               "recommendation": c["recommendation"]} for c in rec["cancer"]],
        "prescriptions": [],
        "prescription_total": 0,
        "note": ("상병명(진단명)은 제공되지 않는다. not_measured 항목은 측정 기록이 없다는 뜻이며 정상이라는 뜻이 아니다. "
                 "이 기록은 결과통보서 샘플(가상 인물)에서 옮긴 시험용 데이터다."),
    }


def judge_phr(rec=None):
    """판정기(medical_eval)가 읽는 phr_cases 레코드 1건."""
    rec = rec or load_records()
    g = rec["general"]
    d = g["date"]
    vals = _numeric(rec)
    vals["시력"] = 1.0          # 좌우 모두 1.0 — 수치 대조가 시력 인용을 기록과 맞출 수 있게
    o = rec["oral"]
    return {
        "case_id": "SAMPLE-PDF",
        "period": {"from": d, "to": d},
        "counts": {"general": 1, "oral": 1, "cancer": len(rec["cancer"]), "prescription": 0},
        "timeline": {k: {"unit": _UNIT.get(k, ""), "count": 1, "direction": None,
                         "series": [{"value": v, "date": d, "year": d[:4], "latest": True}]} for k, v in vals.items()},
        "missing_items": list(_NOT_MEASURED),
        "checkups": {
            "general": [{"date": d, "year": d[:4], "judgment": g["judgment"], "institution": "",
                         "values": vals, "texts": _texts(rec)}],
            "oral": [{"date": o["date"], "year": o["date"][:4], "judgment": o["judgment"],
                      "interpretation": o["interpretation"], "overall": o["overall"], "action": o["action"],
                      "flags": {x["name"]: x["value"] for x in o["teeth"] + o["perio"] + o["interview"]}}],
            "cancer": [{"date": c["date"], "year": c["date"][:4], "exam": c["exam"], "judgment": c["judgment"],
                        "recommendation": c["recommendation"], "institution": "", "aligned": True}
                       for c in rec["cancer"]],
        },
        "prescriptions": [],
    }


def local_answer(question, scope=None):
    """기준 답변(운영 답변 형식). scope = {kind: general|oral|cancer, tab?, exam?}."""
    return _answers.answer(load_records(), question or "", scope or {})
