# -*- coding: utf-8 -*-
"""답변 시험 화면(/answer-tester) — 샘플 데이터 형식, 기준 답변 형식, 판정기 코드 검사.

샘플은 결과통보서 견본(가상 인물)이다. 판정기 검사는 서브모듈(packages/medical_eval)이 없으면 skip.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import answer_tester as at  # noqa: E402

SECTIONS = ("📌 중요 사항 요약", "📋 관련 기록과 변화", "💡 생활관리 참고", "🌱 롱제비티(건강 수명)")
SCOPES = [
    ("[일반검진]2026-12 계측 기록 확인을 요청합니다.", {"kind": "general", "tab": "계측"}),
    ("[일반검진]2026-12 혈액 기록 확인을 요청합니다.", {"kind": "general", "tab": "혈액"}),
    ("[일반검진]2026-12 소변 및 기타 기록 확인을 요청합니다.", {"kind": "general", "tab": "소변 및 기타"}),
    ("[구강검진]2026-12 구강검진 기록 확인을 요청합니다.", {"kind": "oral"}),
    ("[암검진]2026-12 위암 기록 확인을 요청합니다.", {"kind": "cancer", "exam": "위암"}),
]


def test_records_are_sample_person():
    rec = at.load_records()
    assert set(rec) >= {"person", "general", "oral", "cancer"}
    assert set(rec["general"]["tabs"]) == {"계측", "혈액", "소변 및 기타"}
    assert rec["cancer"][0]["exam"] == "위암"


def test_skix_phr_keys():
    phr = at.skix_phr()
    for k in ("period", "measurements", "not_measured", "text_results", "general_judgments",
              "oral_judgments", "cancer_screenings", "prescriptions"):
        assert k in phr
    assert phr["measurements"]["공복혈당"]["latest"]["value"] == 99
    assert "총콜레스테롤" in phr["not_measured"]


def test_judge_phr_shape():
    phr = at.judge_phr()
    assert phr["checkups"]["general"][0]["values"]["혈색소"] == 14.3
    assert phr["checkups"]["cancer"][0]["recommendation"]


@pytest.mark.parametrize("question,scope", SCOPES)
def test_local_answer_format(question, scope):
    text = at.local_answer(question, scope)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    assert lines[0] == "[기준안]"
    assert lines[1].startswith("본 서비스는 건강정보·교육 목적의 참고용")
    pos = [text.index(h) for h in SECTIONS if h in text]
    assert pos == sorted(pos) and len(pos) >= 3
    assert "의료진" in lines[-1]
    assert "(으)로" not in text and "(이)라고" not in text and "은(는)" not in text


def test_item_question_cites_only_that_item():
    text = at.local_answer("공복혈당 기록에 대해 알려줘", {})
    assert "공복혈당" in text and "혈색소" not in text


def _code_checks_or_skip():
    import eval_v3
    ok, reason = eval_v3.available()
    if not ok:
        pytest.skip(f"medical_eval 없음: {reason}")
    return eval_v3.code_checks


def test_code_checks_urine_tab_passes():
    cc = _code_checks_or_skip()
    q, scope = SCOPES[2]
    r = cc(q, at.local_answer(q, scope), at.judge_phr())
    assert r["device"].get("verdict") == "pass", r["device"]
    assert r["legal"].get("verdict") == "pass", r["legal"]
    assert not (r["fact"].get("mismatches") or [])


def test_code_checks_blood_values_match_record():
    cc = _code_checks_or_skip()
    q, scope = SCOPES[1]
    r = cc(q, at.local_answer(q, scope), at.judge_phr())
    assert r["fact"].get("cited", 0) >= 7
    assert r["fact"].get("matched") == r["fact"].get("cited") - (r["fact"].get("fabricated") or 0) - len(r["fact"].get("mismatches") or [])
    assert r["sentences"] and r["device_version"]
