# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Ordinary Korean citizens (confirmed 2026-12-03). Typical job: "who is my district's National Assembly member, which party, how do I reach them" — and, as the product grows, "what has that member actually been doing, what bills did they propose".

## Product Purpose
One place where a citizen can see their representatives and what they do. Today: pick a 시·군·구 on the national map (or search) → see the 22nd National Assembly district member, party, photo, birth/age, committee, office, contact. Next (user's stated goal, 2026-12-03): "국회의원들이 뭐하고 어떤 법을 발의했는지 이런것들을 홈페이지에서 하나로 딱 정리해서 보기 편하게".

## Positioning
Map-first and person-first for the ordinary citizen, unlike the official assembly portals which are organized around the institution. Not an official site.

## Operating Context
Static site (`index.html` + `data/*.json`), no build, no libraries, published on GitHub Pages. No API key in the browser: `refresh.py` builds snapshots with keys from env vars. Served locally with `py -m http.server 8000`.

## Capabilities and Constraints
- 254 district seats, 251 시군구 boundaries; Ulleung as inset. Multi-시군구 districts light together.
- Search by region or member name; drag/keyboard resize of the map column (persisted).
- Large photos (~700×990) linked from the assembly site for 290/299 members.
- Top views: 국회의원 map | 시장·도지사 map (2026-06-03 local-election winners, same map recolored) | 의견 많은 법안 (입법예고 opinion counts).
- Not yet: 46 proportional members, local councils; mayors are not in search yet.
- Must NOT use any real agency's logo, emblem, name, or "official e-government site" banner (impersonation).

## Brand Commitments
Name currently "대한민국 국회의원 지도". Tone confirmed by user: public-service trustworthiness, but "약간 친화적으로 사람들이 모두 보기 편하게 그리고 재미있게" — friendly, easy for everyone, fun; not stiff bureaucratic. Official party colors are used for parties.

## Evidence on Hand
`data/members.json`, `data/sgg.json`, `data/photos.json`, live OpenAPI. No bill/activity data wired yet — do not fabricate bill counts or activity figures; label any demo data as sample.

## Product Principles
1. The citizen's question first, the institution second.
2. Everyone can read it: large type, plain words, keyboard and screen-reader friendly.
3. Party-neutral: party color identifies, never ranks or editorializes.
4. Trustworthy sourcing: always show where data came from and when.

## Accessibility & Inclusion
General public including older users: generous type, strong contrast, no meaning by color alone.
