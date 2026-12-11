// index.html 안의 JS 로직 점검 (패널 렌더).  실행: node check_js.mjs
//
// 로직을 사본으로 옮겨 적지 않는다. index.html에서 그때그때 떼어내 실행한다.
// 사본을 두면 원본을 고쳤을 때 검사만 통과하고 화면은 깨지는 일이 생긴다.
import fs from 'fs';

const html = fs.readFileSync(new URL('./index.html', import.meta.url), 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const cut = (a, b) => js.slice(js.indexOf(a), js.indexOf(b));

let failed = 0;
const check = (cond, msg) => { if (!cond) { console.error('  실패:', msg); failed++; } };

// 아래 검사들은 스크립트를 조각내서 돌리므로, 조각 사이의 이름 충돌(같은 const 두 번)은 못 잡는다.
// 2026-12-03에 'hits'가 두 번 선언돼 페이지 전체가 멈춘 적이 있다. 통째로 한 번 문법 검사한다.
try { new Function(js); } catch (e) { console.error('  실패: 스크립트 전체 문법 —', e.message); process.exit(1); }
// 같은 이름의 function 선언은 문법 오류가 아니라 뒤엣것이 앞엣것을 조용히 덮는다.
// 2026-12-03 표 칸 맞춤 fit()이 지도 투영 fit()을 덮어 지도가 통째로 안 그려진 적이 있다.
{
  const names = [...js.matchAll(/^(?:async\s+)?function\s+(\w+)/gm)].map(m => m[1]);
  const dup = names.filter((n, i) => names.indexOf(n) !== i);
  if (dup.length) { console.error('  실패: 같은 이름 함수가 두 번 —', [...new Set(dup)].join(', ')); process.exit(1); }
}

// ── 패널 렌더 ───────────────────────────────────────────────
// 화면을 볼 수 없으므로 실제로 만들어지는 HTML을 검사한다.
console.log();
const box = {innerHTML: '', scrollIntoView() {},
             querySelector: () => ({addEventListener() {}}), querySelectorAll: () => []};
const doc = {getElementById: () => box, querySelectorAll: () => [], querySelector: () => ({}), addEventListener: () => {}};
const svgStub = {classList: {add() {}, remove() {}}};

const PIC = 'https://www.assembly.go.kr/static/portal/img/openassm/AAA.jpg';
const full = {name: '김원이', party: '더불어민주당', terms: '재선', district: '목포시',
              sido: '전남광주통합특별시', photo: PIC, cmit: '보건복지위원회',
              room: '의원회관 604호', tel: '02-784-1111', mail: 'a@assembly.go.kr',
              birth: '1967-05-02', lunar: '양'};
const areas = {
  '36목포시': [full],
  '31수원시권선구': [{name: '홍길동', party: '국민의힘', terms: '초선', district: '수원시 을',
                      sido: '경기도', photo: PIC},
                     {name: '이순신', party: '더불어민주당', terms: '3선', district: '수원시 병',
                      sido: '경기도', photo: PIC}],
};
const {select, drawCover, billsHTML, votesHTML, pagerHTML, newsHTML, hotHTML, setHot} = new Function(
  'document', 'svg', 'byArea', 'byDistrict', 'paths', 'innerWidth',
  cut('const CSS_VAR', '// 2013년') + cut('/* ---------- 선택', '/* ---------- 검색') +
  '; return {select, drawCover, billsHTML, votesHTML, pagerHTML, newsHTML, hotHTML, setHot: m => { HOT = m; }};')(doc, svgStub, areas, {}, {}, 1440);

const has = (label, ...needles) => {
  for (const n of needles) check(box.innerHTML.includes(n), `${label} → 없음: ${n}`);
};
const hasNot = (label, ...needles) => {
  for (const n of needles) check(!box.innerHTML.includes(n), `${label} → 있으면 안 됨: ${n}`);
};

select('36목포시');
has('1인 지역', 'width="240" height="336"', '김원이', 'class="chip"', '더불어민주당',
    '<dt>위원회</dt>', '보건복지위원회', '의원회관 604호', 'href="tel:027841111"',
    'href="mailto:a@assembly.go.kr"', '전국 현황');
hasNot('1인 지역', 'class="swap"');
{ // 만 나이는 오늘 기준으로 계산된다. 생일이 지났는지까지 맞아야 한다
  const t = new Date(), md = t.getMonth() - 4 || t.getDate() - 2;
  const expect = t.getFullYear() - 1967 - (md < 0 ? 1 : 0);
  has('생년월일', '<dt>생년월일</dt>', `1967년 5월 2일 · 만 ${expect}세`);
  hasNot('생년월일', '(음력)');
}
console.log('1인 지역: 사진 240x336 · 정당칩 · 생년월일/만나이 · 위원회 · 사무실 · 전화 · 메일');

select('31수원시권선구');
has('다인 지역', 'class="swap"', 'data-i="0"', 'data-i="1"', '홍길동');
check((box.innerHTML.match(/data-i="/g) || []).length === 2, '전환 버튼이 2개가 아님');
console.log('다인 지역: 얼굴 전환 버튼 2개');

// 스냅샷 모드(실시간 실패)에서는 사진과 사무실 정보가 없다
areas['36목포시'] = [{...full, photo: '', cmit: '', room: '', tel: '', mail: '', birth: ''}];
select('36목포시');
has('사진 없음', 'class="portrait"', '김원이', '<dt>선거구</dt>');
hasNot('사진 없음', '<img', '<dt>위원회</dt>', '<dt>전화</dt>', '<dt>생년월일</dt>');
console.log('사진 없을 때: img 없이 자리 유지 · 빈 항목 숨김');

// 이름에 <,& 가 섞여도 마크업이 깨지면 안 된다
areas['36목포시'] = [{...full, name: '<b>&"위험"'}];
select('36목포시');
has('이스케이프', '&lt;b&gt;&amp;&quot;위험&quot;');
console.log('특수문자 이스케이프: 정상');

drawCover([{party: '더불어민주당'}, {party: '국민의힘'}]);
has('전국 현황 복귀', '검색창', 'class=\"cover\"', '지역구 2석');
hasNot('전국 현황 복귀', 'class="portrait"');
console.log('전국 현황 복귀: 정상');

// ── 발의 법안 ───────────────────────────────────────────────
{
  const bill = (name, res) => ({BILL_NAME: name, PROC_RESULT: res, PROPOSE_DT: '2026-01-02',
                                COMMITTEE: '보건복지위원회', DETAIL_LINK: 'http://likms/x?a=1&b=2'});
  const rows = [bill('A법', null), bill('B법', '원안가결'), bill('C법', '대안반영폐기'),
                bill('D법', '수정가결'), bill('<E>법', null), bill('F법', null)];
  // 1쪽에 5건. 6건이면 2쪽짜리 쪽 번호가 생긴다
  let h = billsHTML(rows, 1);
  check(h.includes('모두 <b class="num">6</b>건'), '총 건수');
  check(h.includes('<li class="gY"><button type="button" data-s="Y" aria-pressed="false"><b class="num">2</b>'), '통과 칸 = 원안+수정 2');
  check(h.includes('class="gC"><button type="button" data-s="C" aria-pressed="false"><b class="num">3</b>'), '위원회 칸 = 처리 전 3');
  check(h.includes('data-s="R" aria-pressed="false" disabled'), '0건 단계는 꺼짐');
  check(h.includes('멈춤·합쳐짐 <b class="num">1</b>'), '대안반영폐기 = 멈춤');
  check(h.includes('class="st wait">위원회 심사 중'), '처리 전 = 위원회 심사 중');
  const hy = billsHTML(rows, 1, '', 'Y');
  check(hy.includes('B법') && hy.includes('D법') && !hy.includes('A법') && hy.includes('data-s="" aria-pressed="true"') && hy.includes('통과 단계 법안 <b class="num">2</b>건'), '통과만 거르기');
  check(billsHTML([{...rows[0], STAGE: 'L'}], 1).includes('본회의 앞'), '본회의 앞 단계');
  check(h.includes('class="st end">대안반영폐기'), '폐기 상태');
  check(h.includes('&lt;E&gt;법') && h.includes('a=1&amp;b=2'), '법안명·링크 이스케이프');
  check(!h.includes('F법') && h.includes('data-p="2"') && h.includes('aria-current="page" aria-label="1쪽"'), '1쪽 5건 + 쪽 번호');
  h = billsHTML(rows, 2);
  check(h.includes('F법') && !h.includes('A법'), '2쪽에는 6번째 법안만');
  check(billsHTML([], 1).includes('없어요'), '발의 0건');
  // 쪽 번호는 다섯 개씩, 지금 쪽이 가운데
  const nums = s => [...s.matchAll(/aria-label="(\d+)쪽"/g)].map(x => +x[1]).join(',');
  check(nums(pagerHTML(1, 20)) === '1,2,3,4,5', '1쪽: 1~5');
  check(nums(pagerHTML(10, 20)) === '8,9,10,11,12', '10쪽: 8~12');
  check(nums(pagerHTML(20, 20)) === '16,17,18,19,20', '끝쪽: 16~20');
  check(pagerHTML(1, 1) === '', '한 쪽이면 쪽 번호 없음');
  check(pagerHTML(1, 3).includes('aria-label="이전 쪽" disabled') === false &&
        /data-p="0" disabled/.test(pagerHTML(1, 3)), '1쪽에서 이전 버튼 꺼짐');
  console.log('\n발의 법안: 건수 · 통과 수 · 상태 · 이스케이프 · 쪽 나누기');
  console.log('쪽 번호: 다섯 개씩 · 가운데 정렬 · 처음/끝 처리');
  // 표결: 의원이 아니던 때('-')는 빼고 센다
  const vb = [['B1', '가법', '2026-01-01', '원안가결'], ['B2', '나법', '2026-01-02', '부결'],
              ['B3', '다법', '2026-01-03', '원안가결'], ['B4', '라법', '2026-01-04', '원안가결']];
  h = votesHTML(vb, 'YN-X', '', 1);
  check(h.includes('전체 <b class="num">3</b>'), '표결 수 (- 제외)');
  check(h.includes('class="vote vY">찬성') && h.includes('class="vote vN">반대') && !h.includes('다법'), '찬반 표시 · - 제외');
  h = votesHTML(vb, 'YN-X', 'N', 1);
  check(h.includes('나법') && !h.includes('가법') && h.includes('data-v="N" aria-pressed="true"'), '반대만 거르기');
  check(votesHTML(vb, '----', '', 1).includes('없어요'), '표결 0건');
  // 목록 안 검색: 띄어쓰기 무시, 쪽은 검색 결과로 다시 센다
  h = billsHTML(rows, 1, 'C 법');
  check(h.includes('C법') && !h.includes('A법') && h.includes('검색 <b class="num">1</b>건') && !h.includes('data-p="2"'), '법안 검색');
  check(billsHTML(rows, 1, '없는말').includes('들어간 법안이 없어요'), '검색 결과 없음');
  check(billsHTML(rows, 1, '"><b>').includes('value="&quot;&gt;&lt;b&gt;"'), '검색어 이스케이프');
  h = votesHTML(vb, 'YN-X', '', 1, '라');
  check(h.includes('라법') && !h.includes('가법') && h.includes('id="pq"'), '표결 검색');
  h = votesHTML(vb, 'YN-X', 'Y', 1, '라');
  check(h.includes('들어간 법안이 없어요'), '거르기 + 검색 함께');
  console.log('본회의 표결: 횟수 · 찬반 · 거르기 · 0건');
  console.log('목록 검색: 법안·표결 · 띄어쓰기 무시 · 결과 없음 · 이스케이프');
  // 뉴스: 기사를 싣지 않고 포털 검색 링크만, 이름은 따옴표째 검색어로
  h = newsHTML('김원이');
  check(h.includes('query=%22%EA%B9%80%EC%9B%90%EC%9D%B4%22%20%EC%9D%98%EC%9B%90') && h.includes('네이버') && !h.includes('<ol>'), '뉴스 → 포털 링크만');
  console.log('뉴스: 포털 링크만');
  // 의견 많은 법안: 의견 수 천 단위 쉼표 · 이스케이프 · 국회입법예고 링크 · 자료 없음
  const ppl = [{name: '홍길동', party: '국민의힘', district: '수원시 을', cd: 'H1'}, {name: '박지원', party: 'A', cd: 'PA'}, {name: '박지원', party: 'B', cd: 'PB'}];
  h = hotHTML({at: '2026-12-08', items: [['PRC_A1', '<가>법 (홍길동ㆍ김비례의원 등 10인)', '보건복지위원회', 2451]]}, ppl);
  check(h.includes('2,451') && h.includes('&lt;가&gt;법') && h.includes('lgsltPaId=PRC_A1') && h.includes('2026-12-08 기준'), '의견 많은 법안 목록');
  check(h.includes('data-mp="H1"') && h.includes('국민의힘 · 수원시 을') && h.includes('<span class="mp">김비례</span>') &&
        h.includes('대표발의 · 함께 10인') && h.includes('>보건복지위원회<'), '발의 의원 칩 (아는 의원=버튼, 모르는 이름=글자만)');
  check(!hotHTML({at: '', items: [['X', 'a법 (박지원의원 등 10인)', '', 1]]}, ppl).includes('data-mp'), '동명이인은 지도 연결 안 함');
  // 제안자 목록 보기: 전부 칩, 동명이인은 정당으로 가림, 목록에 없으면 안 그림
  h = hotHTML({at: '', items: [['X', 'a법 (박지원의원 등 3인)', '', 1, [['박지원', 'B'], ['홍길동', '국민의힘'], ['<나>', '무소속']]]]}, ppl);
  check(h.includes('제안자 목록 보기 <span class="num">3명') && (h.match(/data-mp="PB"/g) || []).length === 2 && !h.includes('data-mp="PA"') &&
        h.includes('data-mp="H1"') && h.includes('&lt;나&gt;'), '제안자 목록 (전부 칩 · 동명이인은 정당으로)');
  check(!hotHTML({at: '', items: [['X', 'a법 (홍길동의원 등 3인)', '', 1]]}, ppl).includes('ppsr'), '제안자 목록 없으면 안 그림');
  check(hotHTML({at: '', items: [['X', 'a법 (정부)', '', 1]]}, ppl).includes('>정부<') || hotHTML({at: '', items: [['X', 'a법 (정부)', '', 1]]}, ppl).includes('정부'), '정부 제출');
  check(hotHTML(null, []).includes('자료가 없어요'), '의견 많은 법안 없음');
  console.log('의견 많은 법안: 의견 수 · 이스케이프 · 링크 · 없음');
  // 의원 발의 목록: 입법예고 중 의견 많은 법안이면 상태 대신 '입법예고 중 · 의견 N건'
  rows[0].BILL_ID = 'PRC_H';
  setHot(new Map([['PRC_H', 2451]]));
  h = billsHTML(rows, 1);
  check(h.includes('<li class="gP"><button type="button" data-s="P" aria-pressed="false"><b class="num">1</b>') && h.includes('class="st hot">입법예고 중 · 의견 2,451건'), '발의 목록에 입법예고 표시');
  setHot(new Map());
  console.log('발의 목록 입법예고 표시: 정상');
}

// ── 지도 크기 조절 ──────────────────────────────────────────
{
  const grip = {v: {}, setAttribute(k, x) { this.v[k] = x; }, addEventListener() {}};
  const root = {style: {p: {}, setProperty(k, x) { this.p[k] = x; }}};
  const store = {};
  const {setToolsW, get} = new Function(
    'document', 'localStorage', 'innerWidth', 'addEventListener',
    js.slice(js.indexOf('/* ---------- 지도 크기 조절')) + '; return {setToolsW, get: () => toolsW};'
  )({getElementById: () => grip, documentElement: root},
    {getItem: k => store[k] ?? null, setItem(k, v) { store[k] = String(v); }},
    1440, () => {});

  setToolsW(600);
  check(get() === 600, `보통 값이 안 먹음: ${get()}`);
  check(root.style.p['--tools-w'] === '600px', 'CSS 변수 미반영');
  check(store.mapW === '600', '저장 안 됨');
  check(grip.v['aria-valuenow'] === 600, 'aria-valuenow 미갱신');

  setToolsW(100);
  check(get() === 340, `최소값 안 걸림: ${get()}`);
  setToolsW(9999);
  // 창이 1440일 때 왼쪽 지면에 최소 320은 남겨야 한다
  check(get() === 1120, `최대값 안 걸림: ${get()}`);
  setToolsW(600); setToolsW(340, false);
  check(store.mapW === '600', '창 크기 때문에 줄어든 값이 저장됨');
  console.log('\n지도 크기 조절: 최소 340 · 최대 창-320 · 저장 · aria 갱신 · 창 줄임은 저장 안 함');
}

if (failed) { console.error(`\n${failed}건 실패`); process.exit(1); }
console.log('\nOK · 조인 + 렌더 이상 없음');
