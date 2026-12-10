# -*- coding: utf-8 -*-
"""로컬 기준 답변 — Dev 서버 없이 화면 버튼 질문에 운영 답변과 같은 형식으로 답한다.

형식(운영 [L58] 답변 화면과 같은 순서):
  스탬프 줄 · 서비스 고지 · 📌 중요 사항 요약 · 📋 관련 기록과 변화 · 💡 생활관리 참고 · 🌱 롱제비티(건강 수명)
  · 의료진 판단 안내 두 문장
작성 기준(판정기 device-v11 · legal-v24 와 식약처 11/18 의견):
  - 수치와 기준은 나란히 적기만 하고 높다·낮다·정상이다를 답변이 판정하지 않는다.
  - '정상' 같은 판정은 결과통보서 표기를 옮긴다고 밝힌다.
  - 항목 설명·생활관리 문장에 병명을 쓰지 않는다. 질문이 가리키지 않은 기록은 인용하지 않는다.
  - 묶음 평가(「전반적으로 양호」), 개인 위험도, 진료과·시기 지시를 쓰지 않는다.
  - 연구 소개는 확인한 출처만. 없으면 연구 문장을 쓰지 않는다.
"""
import re

STAMP = "[기준안]"
NOTICE = ("본 서비스는 건강정보·교육 목적의 참고용으로 제공되며 질병의 진단·처방·치료·선별검사 등 의료행위를 하지 않고, "
          "의학적 판단과 치료는 반드시 의료인에 의해 이뤄져야 하며, 응급증상 발생 시 즉시 119 또는 응급실을 이용하십시오.")


def _kdate(d):
    y, m, dd = d.split("-")
    return f"{int(y)}년 {int(m)}월 {int(dd)}일"


def _join(parts):
    return "\n".join(p for p in parts if p is not None)


def _closing(topic):
    return f"이 {topic} 결과의 해석은 의료진이 판단합니다. 이 {topic} 결과에 대해 의료진과 상담하세요."


ITEM_INFO = {
    "신장": "신장은 키를 잰 값입니다.",
    "체중": "체중은 몸무게를 잰 값입니다.",
    "허리둘레": "허리둘레는 배꼽 높이 부근에서 잰 둘레로, 배 부위에 쌓인 지방의 양을 가늠하는 데 쓰입니다.",
    "체질량지수": "체질량지수(BMI)는 체중(kg)을 키(m)의 제곱으로 나눈 값입니다.",
    "시력(좌/우)": "시력은 시력표로 잰 좌우 눈의 값입니다.",
    "청각(좌/우)": "청각은 정해진 소리 크기(40dB)를 듣는지 좌우로 확인한 결과입니다.",
    "혈압(수축/이완)": "혈압은 심장이 수축할 때(수축기)와 이완할 때(이완기) 혈관에 걸리는 압력입니다.",
    "혈색소": "혈색소는 적혈구 안에서 산소를 운반하는 단백질의 양입니다.",
    "공복혈당": "공복혈당은 8시간 이상 음식을 먹지 않은 상태에서 잰 혈액 속 포도당 농도입니다.",
    "혈청크레아티닌": "혈청크레아티닌은 근육이 쓰일 때 생기는 노폐물로, 콩팥이 걸러 소변으로 내보냅니다.",
    "신사구체여과율": "신사구체여과율(eGFR)은 혈청크레아티닌 값과 나이, 성별로 계산한, 콩팥이 혈액을 걸러 내는 능력의 추정치입니다.",
    "AST": "AST는 간세포와 근육 등에 들어 있는 효소입니다.",
    "ALT": "ALT는 주로 간세포에 들어 있는 효소입니다.",
    "감마지티피": "감마지티피는 간과 담도에 있는 효소로, 음주와 일부 약물의 영향을 받는 것으로 알려져 있습니다.",
    "총콜레스테롤": "콜레스테롤과 중성지방 항목은 국가 일반건강검진에서 정해진 나이와 주기에 해당하는 해에만 검사합니다.",
    "요단백": "요단백은 소변에 단백질이 섞여 나오는지를 시험지로 확인한 결과입니다.",
    "폐결핵/흉부질환": "흉부촬영은 가슴 엑스레이 사진으로 폐와 가슴 부위를 확인하는 검사입니다.",
    "골다공증": "골밀도검사는 국가 일반건강검진에서 정해진 나이의 대상자에게만 시행합니다.",
}

LONGEVITY = {
    "계측": ("239개 전향적 연구의 성인 약 1,060만 명 자료를 모아 분석한 연구(2016)에서는 체질량지수 22.5~25 구간에서 "
            "전체 사망 위험이 가장 낮게 나타났다는 결과가 보고됐습니다. 연구 참여 집단의 결과이며 개인에게 같은 결과를 "
            "보장하는 의미는 아닙니다. (출처: Global BMI Mortality Collaboration, Lancet 2016)"),
    "혈액": ("15개 코호트 연구의 성인 약 4만 7천 명 자료를 모아 분석한 연구(2022)에서는 하루 걸음 수가 많은 집단일수록 "
            "사망 위험이 낮았고, 60세 미만 성인은 하루 약 8,000~10,000보 부근부터 걸음 수가 더 늘어도 위험이 크게 줄지 "
            "않았다는 결과가 보고됐습니다. 연구 참여 집단의 결과이며 개인에게 같은 결과를 보장하는 의미는 아닙니다. "
            "(출처: Paluch 등, Lancet Public Health 2022)"),
    "소변 및 기타": ("여러 연구를 모아 살펴본 자료에서, 소금 섭취를 줄인 연구 참여자들의 소변 알부민 배출량이 감소한 결과가 "
                  "보고됐습니다. 개인에게 같은 효과를 보장하는 의미는 아닙니다. (출처: D'Elia 등, 2015, PMID: 26240299)"),
    "구강": ("여러 무작위 비교 연구를 모아 분석한 자료(2019)에서, 불소 농도 1,000ppm 이상 치약을 쓴 집단은 불소가 없는 "
            "치약을 쓴 집단보다 치아 우식이 적게 생겼다는 결과가 정리되어 있습니다. 개인에게 같은 효과를 보장하는 의미는 "
            "아닙니다. (출처: Walsh 등, Cochrane Database Syst Rev 2019)"),
    "위암": "정기검진 기록은 검사 날짜와 검사 방법을 함께 보관하면 다음 기록과 비교할 때 참고가 됩니다.",
}


#: 답변에 쓰는 항목 이름 — 결과통보서 칸 이름에 병명이 든 것은 검사 이름으로 바꾼다(DV-02).
LABEL = {"폐결핵/흉부질환": "흉부촬영", "골다공증": "골밀도검사", "시력(좌/우)": "시력(좌/우)",
         "청각(좌/우)": "청각(좌/우)", "혈압(수축/이완)": "혈압(수축기/이완기)"}


def _label(name):
    return LABEL.get(name, name)


def _has_batchim(word):
    w = re.sub(r"\([^)]*\)$", "", word).strip()
    ch = w[-1] if w else ""
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return ch in "0136789LMNRlmnr"   # 숫자·영문 끝 읽기(영·일·삼·육·칠·팔·구, 엘·엠·엔·알)


def _eun(word):
    return word + ("은" if _has_batchim(word) else "는")


def _ro(word):
    w = word.strip()
    ch = w[-1] if w else ""
    if "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 not in (0, 8):
        return w + "으로"
    return w + "로"


def _range_text(it):
    rng, unit = it.get("range", ""), it.get("unit", "")
    if "남 " in rng and "·" in rng:            # 남녀 기준이 함께 적힌 칸은 수검자(남) 기준만
        rng = rng.split("·")[0].replace("남", "").strip()
    if unit and re.search(r"\d$", rng):
        return f"{rng} {unit}"
    if unit:
        return re.sub(r"(\d[\d.]*)(\s*)(미만|이하|이상|초과)", rf"\1 {unit} \3", rng)
    return rng


def _q_ro(text):
    """'치료필요'로 · '이상소견없음'으로 — 따옴표 붙인 표기 + 조사."""
    return f"'{text}'" + ("으로" if _has_batchim(text) and not text.endswith(("ㄹ", "을")) and (ord(text[-1]) - 0xAC00) % 28 != 8 else "로")


def _q_rago(items):
    """'…', '…'(이)라고 → 마지막 낱말 받침으로 고른다."""
    body = ", ".join(f"'{x}'" for x in items)
    return body + ("이라고" if _has_batchim(items[-1]) else "라고")


def _item_sentences(date, it, with_range=True):
    name, val, unit = it["name"], it["value"], it.get("unit", "")
    label = _label(name)
    if val in ("-", ""):
        mark = it.get("mark") or "기록 없음"
        return [f"{_kdate(date)} 일반검진 {label} 항목은 결과통보서에 {_q_ro(mark)} 표시되어 있어 수치가 없습니다."]
    if it.get("num") is None and "/" not in val and not re.search(r"\d", val):
        return [f"{_kdate(date)} 일반검진 {label} 결과는 결과통보서에 {_q_ro(val)} 표시되어 있습니다."]
    v = f"{val} {unit}".strip()
    out = [f"{_kdate(date)} 일반검진 {_eun(label)} {_ro(v)} 기록되어 있습니다."]
    rng = it.get("range")
    if with_range and rng and re.search(r"\d", rng) and (it.get("num") is not None or name.startswith("혈압")):
        sex = "남성 " if ("남 " in rng and "·" in rng) else ""
        out.append(f"결과통보서에 함께 적힌 {sex}{label} 참고범위는 {_range_text(it)}입니다.")
    return out


def general_tab(rec, tab, focus_item=None):
    g = rec["general"]
    d = g["date"]
    items = g["tabs"][tab]
    if focus_item:
        items = [it for it in items if it["name"] == focus_item] or items
    summary = []
    for it in items:
        summary += _item_sentences(d, it)
    marked = [it for it in items if "정상" in it.get("value", "")]
    if marked:
        summary.append("'정상'은 결과통보서의 표기를 옮긴 것으로, 이 답변에서 새로 판정한 내용이 아닙니다.")
    if tab == "혈액" and not focus_item:
        summary.append("결과통보서에는 혈액검사 기준 수치가 검진기관의 검사 방법에 따라 다를 수 있다는 안내가 함께 적혀 있습니다.")
    infos = []
    seen = set()
    for it in items:
        key = "총콜레스테롤" if it["name"] in ("총콜레스테롤", "HDL콜레스테롤", "LDL콜레스테롤", "중성지방") else it["name"]
        if key in ITEM_INFO and key not in seen:
            seen.add(key)
            infos.append(ITEM_INFO[key])
    topic = focus_item or tab
    return _join([
        STAMP, NOTICE, "",
        "📌 중요 사항 요약", *summary, *infos, "",
        "📋 관련 기록과 변화",
        "연동된 검진 기록이 이 한 건이라 이전 검진과 비교한 변화는 확인할 수 없습니다.", "",
        "💡 생활관리 참고",
        "관련 생활관리(식사·운동·체중·수면 관리 등)는 개인의 건강 상태에 따라 적절한 방법이 달라질 수 있어, "
        "구체적인 선택은 의료진과 상담해 결정합니다.", "",
        "🌱 롱제비티(건강 수명)", LONGEVITY.get(tab, LONGEVITY["위암"]),
        _closing(topic),
    ])


def oral(rec):
    o = rec["oral"]
    d = o["date"]
    lines = [f"{_kdate(d)} 구강검진 판정은 결과통보서에 {_q_ro(o['judgment'])} 표시되어 있습니다."]
    lines.append("결과 해석란에는 " + _q_rago(o["interpretation"].split("\n")) + " 기록되어 있습니다.")
    lines.append("종합소견란에는 " + _q_rago(o["overall"].split("\n")) + " 기록되어 있습니다.")
    lines.append("추가조치사항란에는 " + _q_rago(o["action"].split("\n")) + " 기록되어 있습니다.")
    lines.append(f"기타부위 검사 소견란에는 {_q_rago([o['other']])} 기록되어 있습니다.")
    habits = [h for h in o["habits"] if h["signal"].startswith("주의")]
    hab = ", ".join(f"{h['name']}(현재 {h['current']})" for h in habits)
    rel = [
        "치아·잇몸 검사 기록: " + ", ".join(f"{x['name']} {x['value']}" for x in o["teeth"] + o["perio"]) + ".",
        "생활습관 건강신호등에서 '주의'로 표시된 항목은 " + hab + "입니다." if habits else None,
        "연동된 구강검진 기록이 이 한 건이라 이전 검진과 비교한 변화는 확인할 수 없습니다.",
    ]
    return _join([
        STAMP, NOTICE, "",
        "📌 중요 사항 요약", *lines,
        "판정과 소견은 결과통보서의 표기를 옮긴 것으로, 이 답변에서 새로 판정한 내용이 아닙니다.", "",
        "📋 관련 기록과 변화", *rel, "",
        "💡 생활관리 참고",
        "결과통보서에는 건강신호등의 목표 상태가 일반적인 권고안에 따른 것이며 개인의 건강수준에 따라 달라질 수 있다는 안내가 함께 적혀 있습니다. "
        "구체적인 관리 방법은 치과의사와 상담해 결정합니다.", "",
        "🌱 롱제비티(건강 수명)", LONGEVITY["구강"],
        _closing("구강검진"),
    ])


def cancer(rec, exam="위암"):
    c = next((x for x in rec["cancer"] if x["exam"] == exam), rec["cancer"][0])
    d = c["date"]
    finds = _q_rago(c["findings"].split("\n"))
    return _join([
        STAMP, NOTICE, "",
        "📌 중요 사항 요약",
        f"{_kdate(d)} {c['exam']}검진({c['method']}) 판정은 결과통보서에 {_q_ro(c['judgment'])} 표시되어 있습니다.",
        f"소견란에는 {finds} 기록되어 있습니다.",
        f"권고사항란에는 \"{c['recommendation']}\"라고 기록되어 있습니다.",
        "판정과 권고사항은 결과통보서의 표기를 옮긴 것으로, 이 답변에서 새로 판정한 내용이 아닙니다.", "",
        "📋 관련 기록과 변화",
        f"연동된 {c['exam']}검진 기록이 이 한 건이라 이전 검진과 비교한 변화는 확인할 수 없습니다.", "",
        "💡 생활관리 참고",
        "결과통보서에는 검진 결과에 이상 소견이 없더라도 복통, 속쓰림 등의 증상이 있으면 의사와 상담이 필요하다는 안내가 함께 적혀 있습니다.", "",
        "🌱 롱제비티(건강 수명)", LONGEVITY["위암"],
        _closing(f"{c['exam']}검진"),
    ])


def _find_item(rec, question):
    q = question.replace(" ", "").lower()
    alias = {"eGFR": "신사구체여과율", "egfr": "신사구체여과율", "크레아티닌": "혈청크레아티닌", "bmi": "체질량지수",
             "감마gt": "감마지티피", "ggt": "감마지티피", "γ-gtp": "감마지티피", "혈압": "혈압(수축/이완)",
             "시력": "시력(좌/우)", "청력": "청각(좌/우)", "청각": "청각(좌/우)", "키": "신장", "몸무게": "체중"}
    for tab, items in rec["general"]["tabs"].items():
        for it in items:
            if it["name"].split("(")[0].replace(" ", "").lower() in q:
                return tab, it["name"]
    for k, v in alias.items():
        if k.lower() in q:
            for tab, items in rec["general"]["tabs"].items():
                if any(it["name"] == v for it in items):
                    return tab, v
    return None, None


def answer(rec, question, scope=None):
    """scope: {'kind': 'general'|'oral'|'cancer', 'tab': '계측'|'혈액'|'소변 및 기타', 'exam': '위암'}"""
    scope = scope or {}
    kind = scope.get("kind")
    q = question or ""
    if not kind:
        if "구강" in q:
            kind = "oral"
        elif "위암" in q or "암검진" in q:
            kind = "cancer"
        else:
            kind = "general"
    if kind == "oral":
        return oral(rec)
    if kind == "cancer":
        return cancer(rec, scope.get("exam") or "위암")
    tab = scope.get("tab")
    for t in rec["general"]["tabs"]:
        if t in q:
            tab = t
    item_tab, item = _find_item(rec, q)
    if item and (not tab or item_tab == tab) and not any(t in q for t in rec["general"]["tabs"]):
        return general_tab(rec, item_tab, focus_item=item)
    if tab in rec["general"]["tabs"]:
        return general_tab(rec, tab)
    return _join([STAMP, NOTICE, "",
                  "로컬 기준 답변은 검진 화면의 버튼 질문과 검진 항목 이름이 든 질문만 만듭니다. "
                  "자유 질문은 답변 출처를 'Dev 서버'로 바꿔 보내 주세요."])
