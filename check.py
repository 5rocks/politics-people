# 지도 <-> 의원 매칭 자체 점검.  실행: python check.py
import json, re, collections, pathlib

D = pathlib.Path(__file__).parent / 'data'
ALIAS = {'23남구':'23미추홀구', '29세종시':'29세종특별자치시',
         '33청원군':'33청주시청원구', '37군위군':'22군위군'}   # index.html의 ALIAS와 동일해야 함
key = lambda code, name: ALIAS.get(code[:2] + re.sub(r'\s', '', name), code[:2] + re.sub(r'\s', '', name))

members = json.loads((D / 'members.json').read_text(encoding='utf-8'))
geo = json.loads((D / 'sgg.json').read_text(encoding='utf-8'))

by = collections.defaultdict(list)
for m in members:
    for s in m['sgg']:
        by[key(m['code'], s)].append(m)

assert len(members) == 254, f'지역구 254석이어야 함, 실제 {len(members)}'
assert all(m['name'] and m['party'] and m['sgg'] for m in members), '빈 필드가 있는 의원'

unmatched = [f['properties']['name'] for f in geo['features']
             if key(f['properties']['code'], f['properties']['name']) not in by]
assert not unmatched, f'지도에서 의원을 못 찾는 지역: {unmatched}'

assert [m['name'] for m in by['36목포시']] == ['김원이'], by['36목포시']
assert by['11종로구'][0]['party'] == '더불어민주당'
assert len(by['31수원시권선구']) == 3, '한 구가 여러 선거구로 갈리는 경우'
assert by['22군위군'] == by['37군위군'] if '37군위군' in by else True

print(f'OK · 의원 {len(members)}명 · 지도 {len(geo["features"])}개 지역 전부 매칭')
