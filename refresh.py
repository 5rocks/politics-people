"""data/members.json의 인물 정보를 열린국회정보 공식 데이터로 갱신한다.

    python refresh.py <인증키>          갱신
    python refresh.py <인증키> --dry    무엇이 바뀌는지만 보기 (갱신 때 비례대표도 data/pr.json에 같이 쓴다)
    python refresh.py <인증키> --photos 고화질 사진 주소 수집 → data/photos.json
    python refresh.py <인증키> --activity 대표발의 · 공동발의 · 본회의 표결 → data/votes.json, data/bills/, data/cosponsor/
    python refresh.py --local           시·도지사 · 시장·군수·구청장(2026 지방선거 당선인, DATA_GO_KR_KEY) → data/local.json
    python refresh.py <인증키> --major  탄핵소추·해임건의·체포동의·임명동의·선출 본회의 처리 결과 → data/major.json
    python refresh.py --hot             입법예고 중 국민 의견이 많은 법안 → data/hot.json (키 필요 없음)
    python refresh.py <인증키> --nec      학력·경력·득표(선관위, 환경변수 DATA_GO_KR_KEY 필요) → data/nec.json
    (인증키 자리에 $env:ASSEMBLY_KEY 를 쓰면 된다)

선거구 관할(어느 시군구인지)은 API에 없다. 그건 위키에서 받아온 것이 유일한 출처이고
선거구 획정은 4년에 한 번뿐이므로 건드리지 않는다. 이 스크립트는 사람 정보만 덮어쓴다.

주의: 이 API는 User-Agent가 없으면 400을 준다. 인증키 문제로 착각하기 쉽다.
"""
import json, re, sys, urllib.request, urllib.parse, pathlib
from concurrent.futures import ThreadPoolExecutor

API = 'https://open.assembly.go.kr/portal/openapi/nwvrqwxyaytdsfvhu'
MEMBER_PAGE = 'https://open.assembly.go.kr/portal/assm/memberInfoPage.do?monaCd='
IMG = 'https://www.assembly.go.kr/static/portal/img/openassm/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36'
DATA = pathlib.Path(__file__).parent / 'data'
OUT = DATA / 'members.json'
PHOTOS = DATA / 'photos.json'
PR = DATA / 'pr.json'

# index.html의 SIDO_CODE와 같은 표를 유지할 것. 한 접두사가 여러 코드에 걸릴 수 있다.
SIDO_CODE = {'서울': ['11'], '부산': ['21'], '대구': ['22'], '인천': ['23'], '광주': ['24'],
             '대전': ['25'], '울산': ['26'], '세종': ['29'], '경기': ['31'], '강원': ['32'],
             '충북': ['33'], '충남': ['34'], '전북': ['35'], '전남': ['36'], '경북': ['37'],
             '경남': ['38'], '제주': ['39'],
             '전남광주통합특별시': ['36', '24']}   # 2026년 전남·광주 통합

squash = lambda s: re.sub(r'[\s·・ㆍ,]', '', str(s or ''))


def fetch(key):
    url = f'{API}?KEY={key}&Type=json&pIndex=1&pSize=300'
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if 'RESULT' in data:
        sys.exit('API 오류: ' + data['RESULT'].get('MESSAGE', ''))
    rows = [r for block in data['nwvrqwxyaytdsfvhu'] if 'row' in block for r in block['row']]
    if not rows:
        sys.exit('빈 응답')
    return rows


def person(r):
    """API 행 → 화면이 쓰는 의원 정보. 공개 사이트는 키 없이 이 스냅샷만 본다(의원실 공개 연락처·위원회·생일까지)"""
    return {'name': r['HG_NM'], 'party': r['POLY_NM'], 'terms': r['REELE_GBN_NM'], 'cd': r.get('MONA_CD'),
            'tel': r.get('TEL_NO'), 'room': r.get('ASSEM_ADDR'), 'mail': r.get('E_MAIL'),
            'cmit': r.get('CMIT_NM'), 'birth': r.get('BTH_DATE'), 'lunar': r.get('BTH_GBN_NM'),
            'sex': r.get('SEX_GBN_NM')}


def write_pr(rows, dry=False):
    """비례대표 의원 → data/pr.json. 지도에 자리가 없어 members.json(지역구)과 따로 둔다. 가나다순."""
    pr = sorted((person(r) for r in rows if str(r.get('ORIG_NM') or '').strip() == '비례대표'), key=lambda m: m['name'])
    print(f'비례대표 {len(pr)}명')
    if not 30 <= len(pr) <= 60:
        sys.exit('비례대표 수가 이상하다. API 표기(ORIG_NM)가 바뀌었는지 확인할 것.')
    if not dry:
        PR.write_text(json.dumps(pr, ensure_ascii=False, indent=0), encoding='utf-8')


def build_index(rows):
    """index.html의 liveMap과 같은 규칙. 시도 코드까지 넣어야 광주 서구갑과 대전 서구갑이 안 뭉개진다."""
    by_code, by_name, dup = {}, {}, set()
    for r in rows:
        parts = str(r.get('ORIG_NM') or '').strip().split()
        pre = parts.pop(0) if len(parts) > 1 and parts[0] in SIDO_CODE else ''
        name = squash(''.join(parts))
        if not name:
            continue
        r['__pre'] = pre
        for c in SIDO_CODE.get(pre, []):
            by_code[c + name] = r
        if name in by_name:
            dup.add(name)
        else:
            by_name[name] = r
    for n in dup:
        del by_name[n]                       # 시도가 달라도 이름이 같으면 버린다
    return by_code, by_name


def get(url, tries=3):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'replace')
    except (urllib.error.URLError, TimeoutError) as e:   # 국회 서버가 가끔 502를 준다. 잠깐 쉬고 다시
        if tries <= 1 or (isinstance(e, urllib.error.HTTPError) and e.code < 500):
            raise
        import time; time.sleep(3)
        return get(url, tries - 1)


def collect_photos(rows):
    """고화질 사진(약 700x990) 주소를 모은다.

    인적사항 API가 주는 사진은 136x160뿐이라 크게 쓰면 뭉개진다.
    큰 사진은 의원 상세페이지 안에 UUID 파일명으로 들어 있고 API로는 얻을 수 없다.
    확장자가 .png인 의원과 .jpg인 의원이 섞여 있으므로 둘 다 받는다.
    선거구 획정만큼 자주 바뀌지 않으니 한 번 모아 두고 쓴다.
    """
    pat = re.compile(r'openassm/new/thumb/([0-9a-f]{32}\.(?:png|jpg))')

    def one(cd):
        try:
            m = pat.search(get(MEMBER_PAGE + cd))
            return cd, (IMG + 'new/' + m.group(1) if m else None)
        except Exception:
            return cd, None

    cds = [r['MONA_CD'] for r in rows if r.get('MONA_CD')]
    with ThreadPoolExecutor(8) as pool:
        found = dict(pool.map(one, cds))

    photos = {cd: url for cd, url in found.items() if url}
    print(f'고화질 사진 {len(photos)}/{len(cds)}명')
    if len(photos) < len(cds) * 0.8:
        sys.exit('수집률이 너무 낮다. 상세페이지 구조가 바뀌었는지 확인할 것.')
    PHOTOS.write_text(json.dumps(photos, ensure_ascii=False, indent=0), encoding='utf-8')
    print(f'{PHOTOS} 저장됨  (없는 의원은 사이트가 136x160으로 대체한다)')


OPEN = 'https://open.assembly.go.kr/portal/openapi/'
VOTES = DATA / 'votes.json'
COSPONSOR = DATA / 'cosponsor'
BILLS = DATA / 'bills'
VOTE_CODE = {'찬성': 'Y', '반대': 'N', '기권': 'A', '불참': 'X'}   # 그 표결 때 의원이 아니었으면 '-'


def api(key, svc, size=1000, **q):
    """열린국회정보 서비스 하나를 끝 페이지까지 받는다."""
    rows, page = [], 1
    while True:
        qs = '&'.join(f'{k}={urllib.parse.quote(str(v))}' for k, v in q.items())
        data = json.loads(get(f'{OPEN}{svc}?KEY={key}&Type=json&pIndex={page}&pSize={size}&{qs}'))
        if 'RESULT' in data:                  # INFO-200 = 데이터 없음
            if data['RESULT'].get('CODE') == 'INFO-200':
                return rows
            sys.exit(f"{svc} 오류: {data['RESULT'].get('MESSAGE')}")
        total = data[svc][0]['head'][0]['list_total_count']
        rows += [r for b in data[svc] if 'row' in b for r in b['row']]
        if len(rows) >= total:
            return rows
        page += 1


def collect_activity(key):
    """공동발의 · 본회의 표결을 의원별로 모은다. API에서 의원별로 거를 수 없어 전부 받아 묶는다.

    data/votes.json        {"bills": [[의안ID, 이름, 표결일, 결과], ...최신순], "by": {의원코드: "YNAX-..."}}
                           by의 n번째 글자가 bills[n]에 대한 그 의원의 표. 299명 x 2천 건이라 한 글자로 줄인다.
    data/cosponsor/코드.json, data/bills/코드.json — write_bills 참고. 의원을 눌렀을 때만 받는다.
    """
    voted = sorted(api(key, 'ncocpgfiaoituanbr', AGE=22), key=lambda r: (r['PROC_DT'] or '', r['BILL_NO']), reverse=True)
    print(f'본회의 표결 안건 {len(voted)}건 — 안건별 표결 받는 중...')

    def votes_of(bill):
        return {r['MONA_CD']: VOTE_CODE.get(r['RESULT_VOTE_MOD'], '-')
                for r in api(key, 'nojepdqqaweusdfbi', size=400, AGE=22, BILL_ID=bill['BILL_ID'])}
    with ThreadPoolExecutor(8) as pool:
        per_bill = list(pool.map(votes_of, voted))

    codes = sorted({cd for v in per_bill for cd in v})
    empty = sum(1 for v in per_bill if not v)
    if empty > len(voted) * 0.05:
        sys.exit(f'표결 결과가 빈 안건이 {empty}건이다. API가 바뀌었는지 확인할 것.')
    VOTES.write_text(json.dumps({
        'at': voted[0]['PROC_DT'] if voted else '',
        'bills': [[b['BILL_ID'], b['BILL_NAME'], b['PROC_DT'], b['PROC_RESULT_CD']] for b in voted],
        'by': {cd: ''.join(v.get(cd, '-') for v in per_bill) for cd in codes},
    }, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{VOTES} 저장됨 ({len(codes)}명, 빈 안건 {empty})')

    bills = api(key, 'nzmimeepazxkubdpn', AGE=22)
    print(f'22대 의원 발의 법안 {len(bills)}건')
    write_bills(bills)


def stage_of(b):
    """법안이 지금 어느 단계인지 한 글자로. 입법예고 중인지는 hot.json(매일)으로 화면에서 따로 덮는다.
    R 접수(위원회 회부 전) · C 위원회 심사 · L 법사위·본회의 앞 · D 처리 끝(가결·폐기·대안반영·철회…)"""
    if b.get('PROC_RESULT'):
        return 'D'
    if b.get('LAW_SUBMIT_DT') or b.get('CMT_PROC_DT'):
        return 'L'
    if b.get('COMMITTEE_DT'):
        return 'C'
    return 'R'


def write_bills(bills):
    """data/bills/코드.json(대표발의) · data/cosponsor/코드.json(공동발의)
    [[의안ID, 이름, 발의일, 처리결과, 소관위, 단계], ...최신순]"""
    co, rep = {}, {}
    for b in sorted(bills, key=lambda r: (r['PROPOSE_DT'] or '', r['BILL_NO']), reverse=True):
        row = [b['BILL_ID'], b['BILL_NAME'], b['PROPOSE_DT'], b['PROC_RESULT'], b.get('COMMITTEE') or '', stage_of(b)]
        # 대표발의(공동 대표면 'A,B'). 공개 사이트에서 키를 브라우저에 두지 않으려고 미리 만든다
        for cd in filter(None, (b.get('RST_MONA_CD') or '').split(',')):
            rep.setdefault(cd.strip(), []).append(row)
        for cd in filter(None, (b.get('PUBL_MONA_CD') or '').split(',')):
            co.setdefault(cd.strip(), []).append(row)
    COSPONSOR.mkdir(exist_ok=True)
    for cd, rows in co.items():
        (COSPONSOR / f'{cd}.json').write_text(json.dumps(rows, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{COSPONSOR} 에 {len(co)}명 저장됨')
    BILLS.mkdir(exist_ok=True)
    for cd, rows in rep.items():
        (BILLS / f'{cd}.json').write_text(json.dumps(rows, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{BILLS} 에 {len(rep)}명 저장됨')


NEC = DATA / 'nec.json'


def collect_nec():
    """선관위 당선인 정보(공공데이터포털) → data/nec.json  {의원코드: {edu, career, job, votes, rate, sgg}}

    22대 총선(2024-04-10) 지역구 당선인이 등록 때 낸 학력·경력과 득표. 열린국회정보 키와 다른
    공공데이터포털 키가 필요하다: 환경변수 DATA_GO_KR_KEY (포털이 준 '인코딩' 키 그대로).
    병역·납세·전과·재산은 이 API에 없다.
    """
    import os
    nk = os.environ.get('DATA_GO_KR_KEY') or sys.exit('환경변수 DATA_GO_KR_KEY 가 없다 (공공데이터포털 인증키)')
    # 22대 총선 + 그 뒤 재·보궐. 나중 선거가 앞선 것을 덮는다(재보궐로 들어온 의원은 그때 등록한 정보)
    ELECTIONS = {'20240410': '2024 총선', '20260603': '2026 재·보궐선거'}
    items = []
    for sg, label in ELECTIONS.items():
        got, page = [], 1
        while True:
            d = json.loads(get('https://apis.data.go.kr/9760000/WinnerInfoInqireService2/getWinnerInfoInqire'
                               f'?serviceKey={nk}&sgId={sg}&sgTypecode=2&numOfRows=100&pageNo={page}&resultType=json'))
            body = d['response'].get('body') or {}
            got += (body.get('items') or {}).get('item') or []
            if len(got) >= int(body.get('totalCount') or 0):
                break
            page += 1
        for i in got:
            i['__el'] = label
        print(f'{label}: {len(got)}명')
        items = [i for i in items if i['name'] not in {g['name'] for g in got}] + got

    members = json.loads(OUT.read_text(encoding='utf-8'))
    out, missed = {}, []
    for m in members:
        if not m.get('cd'):
            continue
        same = [i for i in items if i['name'] == m['name']]
        if len(same) > 1:                              # 동명이인은 선거구 이름으로 가른다
            same = [i for i in same if squash(i['sggName']) == squash(m['district'])]
        if len(same) != 1:
            missed.append(f"{m['name']}({m['district']})")   # 2024 이후 재·보궐 당선 등
            continue
        i = same[0]
        out[m['cd']] = {'edu': i['edu'], 'career': [c for c in (i['career1'], i['career2']) if c],
                        'job': i['job'], 'votes': int(i['dugsu'] or 0), 'rate': i['dugyul'], 'sgg': i['sggName'],
                        'el': i['__el']}
    NEC.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'당선인 {len(items)}명 중 {len(out)}명 연결, 못 붙음 {len(missed)}: {", ".join(missed) or "없음"}')
    print(f'{NEC} 저장됨')


LOCAL = DATA / 'local.json'
# index.html · check.py의 ALIAS와 같아야 한다 (2013년 경계와 지금 행정구역이 다른 곳)
ALIAS = {'23남구': '23미추홀구', '29세종시': '29세종특별자치시', '33청원군': '33청주시청원구', '37군위군': '22군위군'}


def nec_winners(sg, code):
    """선관위 당선인 정보 한 종류를 끝까지 받는다. sgTypecode 2 국회의원 · 3 시도지사 · 4 구시군장"""
    import os
    nk = os.environ.get('DATA_GO_KR_KEY') or sys.exit('환경변수 DATA_GO_KR_KEY 가 없다 (공공데이터포털 인증키)')
    got, page = [], 1
    while True:
        d = json.loads(get('https://apis.data.go.kr/9760000/WinnerInfoInqireService2/getWinnerInfoInqire'
                           f'?serviceKey={nk}&sgId={sg}&sgTypecode={code}&numOfRows=100&pageNo={page}&resultType=json'))
        body = d['response'].get('body') or {}
        got += (body.get('items') or {}).get('item') or []
        if len(got) >= int(body.get('totalCount') or 0):
            return got
        page += 1


def collect_local():
    """2026-06-03 지방선거 당선인 → data/local.json
    {"el": 선거, "people": [[직함, 이름, 정당, 득표율, 득표수, 학력, [경력], 사진 있으면 후보ID], ...],
     "sido": {시도코드: people 번호}, "sgg": {지도 지역 키: [people 번호, ...]}}

    지도 지역(sgg.json 251곳)은 2013년 경계라 일반구로 쪼개져 있다(수원시권선구 등). 시장은 그 구들 모두에 붙인다.
    세종·제주는 기초단체장을 뽑지 않아 시·도지사만 있다. 당선 뒤 사퇴·보궐은 반영되지 않는다.

    사진: 선관위 선거통계시스템의 후보 사진(작은 것, 약 340x400) → data/local_photos/<후보ID>.jpg
    선관위는 http로만 주고 GitHub Pages는 https라 직접 걸면 브라우저가 막는다. 그래서 받아 둔다.
    주소의 Gsg 코드는 API에 없어 선거통계시스템의 선거구 목록(json)에서 얻는다: 종로구 4110100 → Gsg1101.
    """
    SG = '20260603'
    members = json.loads(OUT.read_text(encoding='utf-8'))
    codes = {'광주광역시': {'24'}, '전라남도': {'36'}}   # 통합 지역 기초단체는 선관위가 옛 시도 이름으로 준다
    for m in members:
        codes.setdefault(m['sido'], set()).add(m['code'])   # 전남광주통합특별시는 24, 36 둘
    people, sido, sgg = [], {}, {}

    NEC_SITE = 'http://info.nec.go.kr/'

    def nec_json(path):
        req = urllib.request.Request(NEC_SITE + path, headers={'User-Agent': UA, 'Referer': NEC_SITE})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)['jsonResult']['body']
    # 시도 코드: 시·도지사 선거(3) 목록에만 있는 곳(세종·제주)이 있어 둘을 합친다
    cities = {c['NAME']: str(c['CODE']) for e in (3, 4)
              for c in nec_json(f'bizcommon/selectbox/selectbox_cityCodeBySgJson.json?electionId=00{SG}&electionCode={e}')}
    gsg = {}                                    # (시도, 구시군) → 사진 주소의 Gsg 코드
    for name, cc in cities.items():
        if name in ('세종특별자치시', '제주특별자치도'):
            continue                            # 기초단체장 선거가 없다
        for g in nec_json(f'bizcommon/selectbox/selectbox_getSggCityCodeJson.json?electionId=00{SG}&electionCode=4&cityCode={cc}'):
            gsg[(name, g['NAME'].replace(' ', ''))] = g['CODE'][1:5]
    PHOTOS_DIR = DATA / 'local_photos'
    PHOTOS_DIR.mkdir(exist_ok=True)

    def photo(i, tries):
        """받은 적 있으면 그대로 쓴다. 이미지가 아니면(없는 코드면 html 오류 화면) 다음 코드를 시도한다"""
        hb, out = i['huboid'], PHOTOS_DIR / f"{i['huboid']}.jpg"
        if out.exists():
            return hb
        for code in dict.fromkeys(filter(None, tries)):
            req = urllib.request.Request(f'{NEC_SITE}photo_{SG}/Gsg{code}/Hb{hb}/gicho/thumbnail.{hb}.JPG', headers={'User-Agent': UA})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    body = r.read()
            except Exception:
                continue
            if body[:3] == bytes([0xFF, 0xD8, 0xFF]):    # JPEG
                out.write_bytes(body)
                return hb
        return None

    def add(title, i, tries):
        people.append([title, i['name'], i['jdName'], i['dugyul'], int(i['dugsu'] or 0), i['edu'],
                       [c for c in (i['career1'], i['career2']) if c], photo(i, tries)])
        return len(people) - 1

    for i in nec_winners(SG, 3):
        # 통합특별시처럼 목록에 없는 시도는 옛 시도 코드들을 차례로 시도한다
        n = add(i['sdName'] + ('지사' if i['sdName'].endswith('도') else '장'), i,
                [cities.get(i['sdName'])] + list(cities.values()))
        for c in codes.get(i['sdName']) or sys.exit(f"시도 코드를 모르는 곳: {i['sdName']}"):
            sido[c] = n

    regions = {}
    for f in json.loads((DATA / 'sgg.json').read_text(encoding='utf-8'))['features']:
        k = f['properties']['code'][:2] + re.sub(r'\s', '', f['properties']['name'])
        regions[ALIAS.get(k, k)] = True
    unused = []
    # 2026-07 인천 행정체제 개편으로 새로 생긴 구. 2013 경계 지도에서는 옛 구 자리에 함께 붙인다
    INCHEON = {'영종구': ['중구'], '제물포구': ['중구', '동구'], '검단구': ['서구']}
    for i in nec_winners(SG, 4):
        w = i['sggName'].replace(' ', '')        # wiwName은 '수원시팔달구'처럼 한 구만 줄 때가 있다
        olds = INCHEON.get(w, [w]) if i['sdName'] == '인천광역시' else [w]
        n = add(w + {'구': '청장', '군': '수'}.get(w[-1], '장'), i, [gsg.get((i['sdName'], w))])
        hit = [k for k in regions if k[:2] in codes.get(i['sdName'], ())
               and any(k[2:] == o or (o.endswith('시') and k[2:].startswith(o)) for o in olds)]   # 시 → 그 시의 일반구들
        if not hit:
            unused.append(f"{i['sdName']} {w}")
        for k in hit:
            sgg.setdefault(k, []).append(n)
    left = [k for k in regions if k not in sgg and k[:2] not in ('29', '39')]
    nophoto = [p[0] + ' ' + p[1] for p in people if not p[7]]
    print(f'사진 {len(people) - len(nophoto)}/{len(people)}', '· 없음:', ', '.join(nophoto) or '없음')
    print(f'시·도지사 {len(sido)}개 코드 · 시장·군수·구청장 {len(people) - len(set(sido.values()))}명 → 지도 {len(sgg)}/{len(regions)}곳')
    if unused or left:
        sys.exit(f'못 붙은 당선인: {unused} / 단체장 없는 지역: {left}')
    LOCAL.write_text(json.dumps({'el': '2026-06-03 지방선거', 'people': people, 'sido': sido, 'sgg': sgg},
                                ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{LOCAL} 저장됨')


HOT = DATA / 'hot.json'
PAL = 'https://pal.assembly.go.kr/napal/lgsltpa/lgsltpaOngoing/'


def collect_hot():
    """국회입법예고에서 진행 중인 법안 → data/hot.json
    {"at": 모은 날, "items": 의견 많은 10건 [[의안ID, 법안명(발의자), 소관위, 의견 수, 제안자 [[이름, 정당], ...]], ...],
     "all": {의안ID: 의견 수} 진행 중 전부 — 의원 화면에서 '입법예고 중' 표시·거르기에 쓴다}

    '논란'을 우리가 판단하지 않는다. 국회 사이트가 세는 의견 수(찬반 구분 없음)만 그대로 옮긴다.
    OpenAPI(nknalejkafmvgzmpt)에는 의견 수가 없어 목록 화면을 읽는다.
    """
    import datetime, html
    page = get(PAL + 'list.do?sortCol=OPN_CNT&sortGbn=DESC&pageUnit=1000')   # 진행 중은 수백 건이라 한 쪽에 다 온다
    rows = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', page, re.S):   # 줄 단위로 끊어야 칸이 옆 줄과 섞이지 않는다
        name = re.search(r'lgsltPaId=(PRC_\w+)"\s*class="board_subject">([^<]+)</a>', tr)
        cnt = re.search(r'<td class="align_right">([\d,]+)</td>', tr)
        cmit = re.search(r'<ul class="m_date">\s*<li>[^<]*</li>\s*<li>([^<]*)</li>', tr)
        if name and cnt:
            rows.append((name[1], name[2], cmit[1] if cmit else '', cnt[1]))
    if len(rows) < 5:
        sys.exit(f'입법예고 목록을 {len(rows)}건밖에 못 읽었다. 화면 구조가 바뀌었는지 확인할 것.')
    items = [[i, html.unescape(n).strip(), c.strip(), int(o.replace(',', ''))] for i, n, c, o in rows]
    old = {x[0]: x[4] for x in json.loads(HOT.read_text(encoding='utf-8'))['items'] if len(x) > 4} if HOT.exists() else {}
    add_proposers(items[:10], old, 4)
    HOT.write_text(json.dumps({'at': datetime.date.today().isoformat(), 'items': items[:10],
                               'all': {i[0]: i[3] for i in items}},
                              ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{HOT} 저장됨 (진행 중 {len(items)}건, 최다 의견 {items[0][3]:,})')


PPSR = 'https://likms.assembly.go.kr/bill/bi/popup/billProposer.do?billId='


def proposers(bill_id):
    """의안 화면의 '제안자 목록 보기'(likms 팝업) → [[이름, 정당], ...] 대표발의부터. 키 필요 없음.
    한 쪽에 14명이라 새 이름이 안 나올 때까지 쪽을 넘긴다. 의원이 낸 안건이 아니면 []."""
    out = []
    for page in range(1, 40):
        got = re.findall(r'<p>([^<]+)</p>\s*<p>[^<]*</p>\s*<p class="jdang">([^<]*)</p>', get(f'{PPSR}{bill_id}&page={page}'))
        new = [[n.strip(), p.strip()] for n, p in got if [n.strip(), p.strip()] not in out]
        if not new:
            break
        out += new
    return out


def add_proposers(items, old, at):
    """item[at]에 제안자 목록을 붙인다. 제안자는 바뀌지 않으니 old(이전 파일의 {의안ID: 목록})에 있으면 다시 받지 않는다."""
    todo = [x[0] for x in items if not old.get(x[0])]
    with ThreadPoolExecutor(4) as pool:
        old.update(zip(todo, pool.map(proposers, todo)))
    for x in items:
        del x[at:]
        x.append(old[x[0]])
    print(f'제안자 목록: {sum(1 for x in items if x[at])}/{len(items)}건 (새로 받음 {len(todo)})')


MAJOR = DATA / 'major.json'
MAJOR_KIND = {'탄핵소추안': '탄핵소추안', '해임건의안': '해임건의안', '체포동의안': '체포동의안', '임명동의안': '임명동의안',
              '선출안': '선출안', '추천안': '선출안'}   # 추천안(국회가 위원을 추천)도 국회가 뽑는 자리


def collect_major(key):
    """사람을 두고 국회가 표결하는 안건 → data/major.json  {"at": 최근 처리일, "items": [[의안ID, 의안명, 날짜, 결과, 종류, 찬반 수, 제안자 [[이름, 정당], ...]], ...최신순]}

    처리된 것은 '본회의 처리안건_기타'(nbslryaradshbpbpm): 날짜 = 본회의 처리일.
    아직 처리 안 된 것(결과 '')은 '의안 접수목록'(BILLRCP)에만 있다: 날짜 = 발의일, 의안명에 제안자가 없다.
    무기명 투표라 찬반 수·의원별 표는 API에 없다. 탄핵은 국회 소추까지다(파면 여부는 헌법재판소, API에 없음).
    """
    def kind(name):
        m = re.search(r'\)\s*(\S+안)\s*(?:\([^()]*\))?\s*$', name)   # '대법원장(조희대) 탄핵소추안(…의원 등 180인)'
        return MAJOR_KIND.get(m[1]) if m else None
    items = {r['BILL_ID']: [r['BILL_ID'], r['BILL_NM'].strip(), r['RGS_PROC_DT'] or '', r['PROC_RESULT_CD'] or '', kind(r['BILL_NM'])]
             for r in api(key, 'nbslryaradshbpbpm', AGE=22) if kind(r['BILL_NM'])}
    for r in api(key, 'BILLRCP', ERACO='제22대'):
        if r['BILL_ID'] not in items and not r['PROC_RSLT'] and kind(r['BILL_NM']):
            items[r['BILL_ID']] = [r['BILL_ID'], r['BILL_NM'].strip(), r['PPSL_DT'] or '', '', kind(r['BILL_NM'])]
    items = sorted(items.values(), key=lambda x: x[2], reverse=True)
    add_counts(key, items)
    old = {x[0]: x[6] for x in json.loads(MAJOR.read_text(encoding='utf-8'))['items'] if len(x) > 6} if MAJOR.exists() else {}
    add_proposers(items, old, 6)
    if not any(x[4] == '탄핵소추안' for x in items):
        sys.exit('탄핵소추안이 하나도 없다. API나 의안명 표기가 바뀌었는지 확인할 것.')
    done = [x[2] for x in items if x[3]]
    MAJOR.write_text(json.dumps({'at': max(done), 'items': items}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{MAJOR} 저장됨 ({len(items)}건, 표결 전 {len(items) - len(done)}건)')


# 회의록의 결과 선포: '대통령(윤석열) 탄핵소추안은 총 투표수 300표 중 가 204표, 부 85표, 기권 3표, 무효 8표로서 가결되었음을…'
# PDF에서 뽑은 글자는 띄어쓰기가 들쭉날쭉해 공백을 다 지우고 찾는다. 형식이 제각각이다:
#   '가 192표로서'(부·기권 없음) · '총 투표수 283매' · 문장 중간에 쪽 머리글 '4제428회-제3차(2025년8월27일)'이 끼어듦
PAGE_HEAD = re.compile(r'\d*제\d+회[-－]제\d+차\(\d{4}년\d+월\d+일\)')


def tallies(text):
    """공백 없앤 회의록 본문 → [(앞 글자, [총, 가, 부, 기권, 무효]), ...]. 합이 총 투표수와 안 맞으면 버린다."""
    out = []
    for m in re.finditer(r'총투표수', text):
        seg = PAGE_HEAD.sub('', text[m.start():m.start() + 160]).split('선포')[0]
        n = [re.search(k + r'(\d+)[표매]', seg) for k in ('총투표수', '가', '부', '기권', '무효')]
        if n[0] and n[1]:
            v = [int(x[1]) if x else 0 for x in n]
            if sum(v[1:]) == v[0]:
                out.append((text[max(0, m.start() - 90):m.start()], v))
    return out


def add_counts(key, items):
    """무기명 표결의 찬반 수를 본회의 회의록 PDF에서 찾아 item 끝에 [총, 가, 부, 기권, 무효]를 붙인다. 못 찾으면 None.
    의원별 표는 어디에도 없다. 회의록은 회의 며칠 뒤에 올라오므로 최근 것은 다음 갱신 때 채워진다.
    한 번 찾은 수는 바뀌지 않으니 이전 major.json에서 가져와 PDF를 다시 받지 않는다."""
    from pypdf import PdfReader   # pip install pypdf — 이 기능에만 필요
    import io
    old = {x[0]: x[5] for x in json.loads(MAJOR.read_text(encoding='utf-8'))['items'] if len(x) > 5 and x[5]} if MAJOR.exists() else {}
    todo = [x for x in items if x[3] and x[3] != '폐기' and x[0] not in old]   # 폐기 = 표결이 안 됐거나 불성립이라 선포할 수가 없다
    said = {}   # 회의일 → [(앞 글자, 수), ...]

    import datetime
    def day(dt):
        # 회의가 자정을 넘기면 회의록 날짜가 처리일 전날이다. 그래서 전날 회의록도 본다
        prev = (datetime.date.fromisoformat(dt) - datetime.timedelta(days=1)).isoformat()
        urls = {r['PDF_LINK_URL'] for d in (dt, prev) for r in api(key, 'nzbyfwhwaoanttzje', DAE_NUM=22, CONF_DATE=d) if r.get('PDF_LINK_URL')}
        out = []
        for url in urls:
            out += tallies(re.sub(r'\s+', '', ''.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(get_bytes(url))).pages)))
        return dt, out
    with ThreadPoolExecutor(4) as pool:
        said = dict(pool.map(day, sorted({x[2] for x in todo})))
    for x in items:
        if x[0] in old:
            x.append(old[x[0]])
            continue
        title = re.sub(r'\s+', '', re.sub(r'\([^()]*\)\s*$', '', x[1]))          # '대법원장(조희대)탄핵소추안'
        who = re.search(r'(\([^()]+\)\S+안)$', title)                               # '(조희대)탄핵소추안'
        # 연달아 선포하면 앞 글자에 앞 안건 이름도 들어 있다. 'OOO안은 총 투표수' 바로 앞에 붙은 것만 그 안건의 수다
        hit = [n for pre, n in said.get(x[2], []) if who and re.search(re.escape(who[1]) + '[은는]$', PAGE_HEAD.sub('', pre))]
        x.append(hit[-1] if hit else None)
    print(f'찬반 수: {sum(1 for x in items if x[5])}건 (새로 찾음 {sum(1 for x in todo if x[5])}/{len(todo)})')


def get_bytes(url, tries=3):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read()
    except (urllib.error.URLError, TimeoutError):
        if tries <= 1:
            raise
        import time; time.sleep(3)
        return get_bytes(url, tries - 1)


def main():
    if '--hot' in sys.argv:
        return collect_hot()
    if '--local' in sys.argv:
        return collect_local()
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    key, dry = sys.argv[1], '--dry' in sys.argv

    if '--photos' in sys.argv:
        return collect_photos(fetch(key))
    if '--major' in sys.argv:
        return collect_major(key)
    if '--activity' in sys.argv:
        return collect_activity(key)
    if '--bills' in sys.argv:   # 발의 법안만 다시 (표결 수천 건은 건너뜀)
        return write_bills(api(key, 'nzmimeepazxkubdpn', AGE=22))
    if '--nec' in sys.argv:
        return collect_nec()

    members = json.loads(OUT.read_text(encoding='utf-8'))
    rows = fetch(key)
    write_pr(rows, dry)
    if '--pr' in sys.argv:
        return
    by_code, by_name = build_index(rows)

    changes, missed = [], []
    for m in members:
        name = squash(m['district'])
        r = by_code.get(m['code'] + name) or by_name.get(name)
        if not r:
            missed.append(f"{m['district']} ({m['name']})")
            continue
        # cd(의원코드)는 키 없이 스냅샷으로 볼 때도 공동발의·표결 파일을 찾는 열쇠다
        new = person(r)
        if re.search(r'특별시|광역시|특별자치', r['__pre']):
            new['sido'] = r['__pre']         # 행정구역이 개편되면 API 표기를 따른다
        for k, v in new.items():
            if v and m.get(k) != v:
                changes.append(f"{m['district']} {k}: {m.get(k)} → {v}")
                m[k] = v

    hit = len(members) - len(missed)
    print(f'매칭 {hit}/{len(members)}')
    print('못 붙은 선거구:', ', '.join(missed) or '없음')
    print(f'바뀐 항목 {len(changes)}건')
    for c in changes[:40]:
        print('  ', c)
    if len(changes) > 40:
        print(f'   ... 외 {len(changes) - 40}건')

    if hit / len(members) < 0.9:
        sys.exit('매칭률이 90% 미만이라 저장하지 않는다. 선거구 표기 규칙이 바뀌었는지 확인할 것.')
    if dry:
        print('\n--dry 이므로 저장하지 않음')
        return
    OUT.write_text(json.dumps(members, ensure_ascii=False, indent=0), encoding='utf-8')
    print(f'\n{OUT} 저장됨')


main()
