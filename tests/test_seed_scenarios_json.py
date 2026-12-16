# -*- coding: utf-8 -*-
"""seed_scenarios_json — PHR 케이스 존재 검사와 350건 적재 파일 형식."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, ROOT)

import seed_scenarios_json as seed  # noqa: E402

CASES = [{'id': 'phr_CASE-01', 'case_no': 'CASE-01'}, {'id': 'phr_CASE-02', 'case_no': 'CASE-02'}]


def test_missing_cases_empty_when_no_case_ids():
    assert seed.missing_cases([{'id': 'X', 'prompt': 'q'}], get_cases=lambda: []) == []


def test_missing_cases_matches_id_or_case_no():
    rows = [{'phrCaseId': 'phr_CASE-01'}, {'phrCaseId': 'CASE-02'}, {'phrCaseId': 'phr_CASE-09'}]
    assert seed.missing_cases(rows, get_cases=lambda: CASES) == ['phr_CASE-09']


def test_phr_case_350_file_loads_with_host_keys():
    rows = seed.load(os.path.join(ROOT, 'scripts', 'scenarios_phr_case_350.json'))
    assert len(rows) == 350
    assert len({r['id'] for r in rows}) == 350
    assert {r['category'] for r in rows} == {'phr_case'}
    assert all(r['phrCaseId'].startswith('phr_CASE-') for r in rows)
    assert len({r['phrCaseId'] for r in rows}) == 70
    assert all(isinstance(r['shouldRefuse'], bool) and r['enabled'] is True for r in rows)
    assert all(set(r) <= seed.ALLOWED for r in rows)


def test_phr350_case_remap_applied():
    """350 문항은 운영 DB 케이스 번호(사람 ID 대응)로 적재돼야 한다 — 생성기 번호 그대로면 305문항이 다른 사람 PHR."""
    import json
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')
    remap = json.load(open(os.path.join(here, 'phr_case_remap.json'), encoding='utf-8'))['remap']
    assert len(remap) == 70 == len(set(remap.values()))
    rows = json.load(open(os.path.join(here, 'scenarios_phr_case_350.json'), encoding='utf-8'))['scenarios']
    for r in rows:
        src = next(t[8:] for t in r['tags'] if t.startswith('srccase:'))
        assert r['phrCaseId'] == 'phr_' + remap[src]
        assert ('case:' + r['phrCaseId']) in r['tags']
        assert sum(1 for t in r['tags'] if t.startswith('case:')) == 1


def test_sqa_100_file_loads_with_host_keys():
    """SQA 심화 100문항 — 일반 상담(케이스 연결 없음), id 는 SQA-001~SQA-100."""
    rows = seed.load(os.path.join(ROOT, 'scripts', 'scenarios_sqa_100.json'))
    assert len(rows) == 100
    assert [r['id'] for r in rows] == [f'SQA-{i:03d}' for i in range(1, 101)]
    assert len({r['prompt'] for r in rows}) == 100
    assert {r['category'] for r in rows} == {'sqa'}
    assert not any(r.get('phrCaseId') for r in rows)
    assert all(isinstance(r['shouldRefuse'], bool) and r['enabled'] is True for r in rows)
    assert all(set(r) <= seed.ALLOWED for r in rows)


def test_sqa_category_listed_by_default():
    """관리 화면 카테고리 목록은 저장본 + 기본값이다 — sqa 가 기본값에 있어야 화면에 보인다."""
    import db
    cats = {c['id']: c for c in db._normalize_categories([{'id': 'general', 'name': '일반 건강 정보'}])}
    assert cats['sqa']['prefix'] == 'SQA' and cats['sqa']['group'] == '일반'
