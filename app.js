/* MyGoal — 고교학점제·대입 목표 로드맵
   데이터: data/universities.json(대학·모집단위), curriculum.json(2022 개정 과목), policy.json(제도), meta.json
   저장: localStorage 한 곳. 서버·계정 없음. */
(function () {
    'use strict';

    var STORE_KEY = 'mygoal.v1';
    var MAX_GOALS = 3;

    var state = {
        data: null,          // universities.json
        curriculum: null,    // curriculum.json
        policy: null,        // policy.json
        meta: null,          // meta.json
        region: 'all',
        query: '',
        goals: [],           // [{univId, unitId}]
        view: { type: '공통', area: 'all', onlyGoal: false },
        open: {},            // 펼친 대학 id
        progress: {},        // {과목명: {taken, notOffered, shared}}
        checked: {},         // {마일스톤 id: true}
        custom: {}           // {semId: [{id, title}]}
    };

    /* ---------- 저장 ---------- */
    function loadStore() {
        try {
            var raw = localStorage.getItem(STORE_KEY);
            if (!raw) return;
            var s = JSON.parse(raw);
            if (s && typeof s === 'object') {
                state.goals = Array.isArray(s.goals) ? s.goals.slice(0, MAX_GOALS) : [];
                state.progress = s.progress || {};
                state.checked = s.checked || {};
                state.custom = s.custom || {};
                state.view = Object.assign(state.view, s.view || {});
            }
        } catch (e) { /* 저장값이 깨져도 앱은 뜬다 */ }
    }

    function saveStore() {
        try {
            localStorage.setItem(STORE_KEY, JSON.stringify({
                goals: state.goals,
                progress: state.progress,
                checked: state.checked,
                custom: state.custom,
                view: { type: state.view.type, area: state.view.area, onlyGoal: state.view.onlyGoal }
            }));
        } catch (e) { /* 사생활 보호 모드 등 */ }
    }

    /* ---------- 데이터 접근 ---------- */
    function allUniversities() {
        if (!state.data) return [];
        var out = [];
        state.data.regions.forEach(function (r) {
            r.universities.forEach(function (u) { out.push(Object.assign({ regionId: r.id, regionName: r.name }, u)); });
        });
        return out;
    }

    function findUniversity(id) {
        return allUniversities().filter(function (u) { return u.id === id; })[0] || null;
    }

    function findUnit(goal) {
        var u = findUniversity(goal.univId);
        if (!u) return null;
        var unit = (u.units || []).filter(function (x) { return x.id === goal.unitId; })[0] || null;
        return unit ? { university: u, unit: unit } : null;
    }

    function normName(s) {
        return String(s || '')
            .replace(/[\s\u00a0]/g, '')
            .replace(/([가-힣])III/g, '$1Ⅲ')
            .replace(/([가-힣])II/g, '$1Ⅱ')
            .replace(/([가-힣])I(?!I)/g, '$1Ⅰ');
    }

    function subjectSets(goal) {
        var hit = findUnit(goal);
        if (!hit) return null;
        var unit = hit.unit;
        var core = new Set((unit.core && unit.core.subjects) || []);
        var rec = new Set((unit.recommended && unit.recommended.subjects) || []);
        var coreChoices = (unit.core && unit.core.choices) || [];
        var recChoices = (unit.recommended && unit.recommended.choices) || [];
        var areas = new Set([].concat((unit.core && unit.core.areas) || [], (unit.recommended && unit.recommended.areas) || []));
        var all = new Set();
        core.forEach(function (s) { all.add(s); });
        rec.forEach(function (s) { all.add(s); });
        [coreChoices, recChoices].forEach(function (list) {
            list.forEach(function (c) { (c.from || []).forEach(function (s) { all.add(s); }); });
        });
        return {
            university: hit.university, unit: unit,
            core: core, rec: rec, areas: areas, all: all,
            coreChoices: coreChoices, recChoices: recChoices
        };
    }

    function intersect() {
        var sets = state.goals.map(subjectSets).filter(Boolean);
        if (!sets.length) return { goals: [], common: [], coreAll: [], areasAll: [], empty: true };
        var common = [];
        sets[0].all.forEach(function (name) {
            if (sets.every(function (s) { return s.all.has(name); })) {
                common.push({ name: name, coreInAll: sets.every(function (s) { return s.core.has(name); }) });
            }
        });
        common.sort(function (a, b) {
            if (a.coreInAll !== b.coreInAll) return a.coreInAll ? -1 : 1;
            return a.name.localeCompare(b.name, 'ko');
        });
        var coreAll = common.filter(function (c) { return c.coreInAll; }).map(function (c) { return c.name; });
        var areasAll = [];
        sets[0].areas.forEach(function (a) {
            if (sets.every(function (s) { return s.areas.has(a); })) areasAll.push(a);
        });
        return { goals: sets, common: common, coreAll: coreAll, areasAll: areasAll, empty: false };
    }

    function buildMatrix() {
        var sets = state.goals.map(subjectSets).filter(Boolean);
        var names = new Set();
        sets.forEach(function (s) { s.all.forEach(function (n) { names.add(n); }); });
        var rows = [];
        names.forEach(function (name) {
            var marks = sets.map(function (s) {
                if (s.core.has(name)) return 'core';
                if (s.rec.has(name)) return 'rec';
                var choice = s.coreChoices.concat(s.recChoices).some(function (c) { return (c.from || []).indexOf(name) >= 0; });
                return choice ? 'choice' : '';
            });
            var coreCount = marks.filter(function (m) { return m === 'core'; }).length;
            rows.push({ name: name, marks: marks, coreCount: coreCount });
        });
        rows.sort(function (a, b) {
            if (b.coreCount !== a.coreCount) return b.coreCount - a.coreCount;
            return a.name.localeCompare(b.name, 'ko');
        });
        return rows;
    }

    function goalSubjectMap() {
        var map = new Map(); // name -> {core:boolean, rec:boolean}
        state.goals.map(subjectSets).forEach(function (set) {
            if (!set) return;
            set.core.forEach(function (n) {
                var cur = map.get(n) || { core: false, rec: false };
                cur.core = true; map.set(n, cur);
            });
            set.rec.forEach(function (n) {
                var cur = map.get(n) || { core: false, rec: false };
                cur.rec = true; map.set(n, cur);
            });
            set.coreChoices.concat(set.recChoices).forEach(function (c) {
                (c.from || []).forEach(function (n) {
                    var cur = map.get(n) || { core: false, rec: false };
                    if (!cur.core && !cur.rec) { cur.choice = true; }
                    map.set(n, cur);
                });
            });
        });
        return map;
    }

    function progressRate() {
        var items = allMilestones();
        var done = items.filter(function (m) { return state.checked[m.id]; }).length;
        return { done: done, total: items.length, pct: items.length ? Math.round((done / items.length) * 100) : 0 };
    }

    function allMilestones() {
        var list = [];
        if (!state.data || !state.data.milestones) return list;
        state.data.milestones.semesters.forEach(function (sem) {
            sem.items.forEach(function (item) { list.push(Object.assign({ sem: sem.id }, item)); });
            (state.custom[sem.id] || []).forEach(function (item) { list.push(Object.assign({ sem: sem.id, custom: true }, item)); });
        });
        return list;
    }

    /* ---------- 작은 DOM 도우미 ---------- */
    function el(tag, attrs, children) {
        var node = document.createElement(tag);
        if (attrs) {
            Object.keys(attrs).forEach(function (k) {
                if (k === 'class') node.className = attrs[k];
                else if (k === 'text') node.textContent = attrs[k];
                else if (k === 'html') node.innerHTML = attrs[k];
                else if (k.indexOf('on') === 0) node.addEventListener(k.slice(2), attrs[k]);
                else if (attrs[k] === true) node.setAttribute(k, '');
                else if (attrs[k] !== false && attrs[k] != null) node.setAttribute(k, attrs[k]);
            });
        }
        (children || []).forEach(function (c) {
            if (c == null) return;
            node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
        });
        return node;
    }

    function clear(node) { while (node && node.firstChild) node.removeChild(node.firstChild); }

    /* ---------- 화면: 머리 ---------- */
    function renderHeader() {
        var chip = document.getElementById('dataChip');
        if (chip && state.meta) {
            chip.textContent = '데이터 v' + state.meta.dataVersion + ' · ' + state.meta.lastUpdated + ' · 대학 ' + state.meta.coverage.universities + '곳';
            chip.title = state.meta.notice;
        }
        var band = document.getElementById('basisBand');
        if (band && state.meta) band.textContent = state.meta.notice;
    }

    /* ---------- 화면: 목표 비교 ---------- */
    function renderRegionChips() {
        var box = document.getElementById('regionChips');
        if (!box || !state.data) return;
        clear(box);
        var options = [{ id: 'all', name: '전체' }].concat(state.data.regions.map(function (r) { return { id: r.id, name: r.name }; }));
        options.forEach(function (o) {
            var b = el('button', {
                type: 'button', class: 'chip' + (state.region === o.id ? ' on' : ''),
                'aria-pressed': state.region === o.id ? 'true' : 'false',
                onclick: function () { state.region = o.id; renderRegionChips(); renderPicker(); }
            }, [o.name + (o.id === 'all' ? '' : ' ' + (state.data.regions.filter(function (r) { return r.id === o.id; })[0] || {}).universityCount)]);
            box.appendChild(b);
        });
    }

    function unitText(unit) {
        var core = unit.core || {};
        var rec = unit.recommended || {};
        var choices = (core.choices || []).concat(rec.choices || []).map(function (c) { return (c.from || []).join(' '); });
        return normName([
            unit.college, unit.name,
            (core.text || ''), (rec.text || ''),
            (core.subjects || []).join(' '), (rec.subjects || []).join(' '),
            (core.areas || []).join(' '), (rec.areas || []).join(' '),
            choices.join(' '), unit.note || ''
        ].join(' '));
    }

    function unitMatches(unit, nq) {
        return unitText(unit).indexOf(nq) >= 0;
    }

    function matchQuery(u, nq) {
        if (!nq) return true;
        if (normName([u.name, u.short, u.area, u.regionName].join(' ')).indexOf(nq) >= 0) return true;
        return (u.units || []).some(function (x) { return unitMatches(x, nq); });
    }

    function renderPicker() {
        var box = document.getElementById('pickerList');
        if (!box || !state.data) return;
        clear(box);
        var q = state.query.trim();
        var nq = normName(q);
        var list = allUniversities().filter(function (u) {
            if (state.region !== 'all' && u.regionId !== state.region) return false;
            return matchQuery(u, nq);
        });
        if (!list.length) {
            box.appendChild(el('p', { class: 'empty', text: '조건에 맞는 대학이 없습니다. 검색어를 바꾸거나 권역을 "전체"로 두세요.' }));
            return;
        }
        var groups = {};
        list.forEach(function (u) { (groups[u.regionName] = groups[u.regionName] || []).push(u); });
        Object.keys(groups).forEach(function (regionName) {
            var head = el('p', { class: 'group-head', text: regionName + ' · ' + groups[regionName].length + '곳' });
            box.appendChild(head);
            groups[regionName].forEach(function (u) {
                box.appendChild(renderUniversityRow(u, nq));
            });
        });
    }

    function statusBadge(u) {
        var map = { official: 'lab-official', 'official-direct': 'lab-direct', no_spec: 'lab-nospec', unverified: 'lab-unverified' };
        return el('span', { class: 'badge ' + (map[u.status] || ''), text: u.statusLabel || u.status });
    }

    function renderUniversityRow(u, nq) {
        var goalsHere = state.goals.filter(function (g) { return g.univId === u.id; }).length;
        var open = state.open[u.id];
        var matched = nq ? (u.units || []).filter(function (x) { return unitMatches(x, nq); }).length : 0;
        var row = el('div', { class: 'uni' + (open ? ' open' : '') });
        var head = el('button', {
            type: 'button', class: 'uni-head', 'aria-expanded': open ? 'true' : 'false',
            onclick: function () { state.open[u.id] = !state.open[u.id]; renderPicker(); }
        }, [
            el('span', { class: 'uni-name', text: u.name }),
            el('span', { class: 'uni-meta', text: (u.area ? u.area + ' · ' : '') + (u.stats ? u.stats.units : 0) + '개 모집단위' + (matched ? ' · 일치 ' + matched : '') + (goalsHere ? ' · 지망 ' + goalsHere : '') }),
            statusBadge(u)
        ]);
        row.appendChild(head);
        if (open) {
            var body = el('div', { class: 'uni-body' });
            if (u.dataNote) body.appendChild(el('p', { class: 'note', text: u.dataNote }));
            if (!u.units || !u.units.length) {
                if (!u.dataNote) body.appendChild(el('p', { class: 'note', text: '모집단위 자료가 없습니다.' }));
            } else {
                var units = u.units.filter(function (x) { return unitMatches(x, nq); });
                if (!units.length) units = u.units;
                units.slice(0, 80).forEach(function (unit) {
                    body.appendChild(renderUnitRow(u, unit));
                });
                if (units.length > 80) body.appendChild(el('p', { class: 'note', text: '모집단위가 많아 80개까지만 표시합니다. 검색어로 좁혀 보세요.' }));
            }
            row.appendChild(body);
        }
        return row;
    }

    function joinCap(list, max) {
        if (!list || !list.length) return '';
        var head = list.slice(0, max || 4);
        return head.join('·') + (list.length > head.length ? ' 외 ' + (list.length - head.length) + '과목' : '');
    }

    function renderUnitRow(u, unit) {
        var selected = state.goals.filter(function (g) { return g.unitId === unit.id; })[0];
        var tag = selected ? (state.goals.indexOf(selected) + 1) + '지망' : '담기';
        var summary = [];
        if (unit.core && unit.core.subjects.length) summary.push('핵심 ' + joinCap(unit.core.subjects));
        if (unit.recommended && unit.recommended.subjects.length) summary.push('권장 ' + joinCap(unit.recommended.subjects));
        if (unit.core && unit.core.areas.length) summary.push(unit.core.areas.join('·'));
        if (unit.core && unit.core.choices.length) summary.push('택' + unit.core.choices[0].pick + ' ' + unit.core.choices[0].from.join('/'));
        if (unit.recommended && unit.recommended.choices.length) summary.push('권장 택' + unit.recommended.choices[0].pick + ' ' + unit.recommended.choices[0].from.join('/'));
        if (!summary.length) summary.push(unit.kind === 'no_spec' ? '별도 지정 없음' : (unit.note ? unit.note : '표기 없음'));
        return el('button', {
            type: 'button', class: 'unit' + (selected ? ' on' : ''), 'aria-pressed': selected ? 'true' : 'false',
            onclick: function () { toggleGoal(u, unit); }
        }, [
            el('span', { class: 'unit-title', text: (unit.college ? unit.college + ' ' : '') + unit.name }),
            el('span', { class: 'unit-sub', text: summary.join(' / ') }),
            el('span', { class: 'unit-tag', text: tag })
        ]);
    }

    function toggleGoal(u, unit) {
        var idx = state.goals.findIndex(function (g) { return g.unitId === unit.id; });
        if (idx >= 0) {
            state.goals.splice(idx, 1);
        } else {
            if (u.status === 'unverified') {
                flash('이 대학은 2028 권장과목 자료가 확인되지 않아 지망으로 담을 수 없습니다. 입학처 공지를 확인하세요.');
                return;
            }
            if (state.goals.length >= MAX_GOALS) {
                flash('지망은 3곳까지 담을 수 있습니다. 하나를 빼고 담아 주세요.');
                return;
            }
            state.goals.push({ univId: u.id, unitId: unit.id });
        }
        saveStore();
        renderGoals();
        renderPicker();
        renderRoadmap();
        if (window.innerWidth < 980 && state.goals.length) {
            var cards = document.getElementById('goalCards');
            if (cards) cards.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    }

    function flash(text) {
        var box = document.getElementById('pickerHint');
        if (!box) return;
        box.textContent = text;
        box.classList.add('flash');
        setTimeout(function () { box.classList.remove('flash'); }, 2200);
    }

    function renderGoals() {
        var wrap = document.getElementById('goalCards');
        var count = document.getElementById('goalCount');
        if (count) count.textContent = state.goals.length + '/3';
        if (document.body) document.body.classList.toggle('has-goals', state.goals.length > 0);
        if (!wrap) return;
        clear(wrap);
        if (!state.goals.length) {
            wrap.appendChild(el('div', { class: 'empty-card' }, [
                el('p', { text: '아직 지망을 담지 않았습니다.' }),
                el('p', { class: 'note', text: '왼쪽에서 대학을 펼치고 모집단위를 누르면 1지망부터 담깁니다. 3곳까지 비교할 수 있습니다.' })
            ]));
        }
        state.goals.forEach(function (g, i) {
            var set = subjectSets(g);
            if (!set) return;
            var unit = set.unit;
            var card = el('article', { class: 'goal-card rank' + (i + 1) });
            card.appendChild(el('div', { class: 'goal-head' }, [
                el('span', { class: 'rank-badge', text: (i + 1) + '지망' }),
                el('div', {}, [
                    el('h3', { text: set.university.name }),
                    el('p', { class: 'goal-unit', text: (unit.college ? unit.college + ' ' : '') + unit.name })
                ]),
                el('button', {
                    type: 'button', class: 'mini x', 'aria-label': '이 지망 빼기',
                    onclick: function () { toggleGoal(set.university, unit); }
                }, ['빼기'])
            ]));
            card.appendChild(subjectBlock('핵심 과목', unit.core, 'core'));
            card.appendChild(subjectBlock('권장 과목', unit.recommended, 'rec'));
            if (unit.note) card.appendChild(el('p', { class: 'goal-note', text: unit.note }));
            card.appendChild(el('p', { class: 'goal-source', text: '출처: ' + (set.university.statusLabel || '') }));
            wrap.appendChild(card);
        });

        renderCommon();
        renderMatrix();
    }

    function subjectBlock(title, cell, kind) {
        var box = el('div', { class: 'subj-block ' + kind });
        box.appendChild(el('p', { class: 'subj-label', text: title }));
        var chips = [];
        if (cell && cell.subjects) cell.subjects.forEach(function (s) { chips.push(el('span', { class: 'tag', text: s })); });
        if (cell && cell.areas) cell.areas.forEach(function (a) { chips.push(el('span', { class: 'tag area', text: a + ' 교과' })); });
        if (cell && cell.choices) cell.choices.forEach(function (c) {
            chips.push(el('span', { class: 'tag choice', text: c.from.join(' / ') + ' 중 ' + c.pick + '과목' }));
        });
        if (!chips.length) {
            var raw = cell && cell.text ? String(cell.text).trim() : '';
            chips.push(el('span', { class: 'tag none', text: raw || '표기 없음' }));
        }
        box.appendChild(el('div', { class: 'tags' }, chips));
        return box;
    }

    function renderCommon() {
        var box = document.getElementById('commonBody');
        if (!box) return;
        clear(box);
        if (!state.goals.length) {
            box.appendChild(el('p', { class: 'note', text: '지망을 담으면 세 목표에 공통으로 나오는 과목을 계산해 보여 줍니다.' }));
            return;
        }
        var res = intersect();
        if (state.goals.length === 1) {
            box.appendChild(el('p', { class: 'note', text: '지망을 하나만 담았습니다. 2~3곳을 더 담으면 공통 과목이 계산됩니다.' }));
            return;
        }
        var head = el('p', { class: 'common-lead' });
        if (res.common.length) {
            head.innerHTML = '세 지망(또는 담은 지망) 모두에서 이름이 나오는 과목 <strong>' + res.common.length + '개</strong>' + (res.coreAll.length ? ' · 그중 핵심 과목 <strong>' + res.coreAll.length + '개</strong>' : '');
        } else {
            head.textContent = '이름이 겹치는 과목이 없습니다. 아래 compares 표에서 지망별 과목을 나란히 보세요.';
        }
        box.appendChild(head);
        if (res.common.length) {
            var list = el('div', { class: 'common-tags' });
            res.common.forEach(function (c) {
                list.appendChild(el('span', { class: 'tag ' + (c.coreInAll ? 'core' : 'rec'), text: c.name }));
            });
            box.appendChild(list);
        }
        if (res.areasAll.length) {
            box.appendChild(el('p', { class: 'note', text: '담은 지망 모두가 요구하는 교과(군): ' + res.areasAll.join(', ') }));
        }
        var caveat = el('p', { class: 'note' });
        caveat.textContent = '교과(군) 단위 표기와 "A/B 중 1과목" 같은 조건부 표기는 과목 교집합 계산에서 빠집니다. 각 지망 카드의 조건을 함께 보세요.';
        box.appendChild(caveat);
    }

    function renderMatrix() {
        var section = document.getElementById('matrixBlock');
        var table = document.getElementById('matrixTable');
        if (!section || !table) return;
        clear(table);
        if (state.goals.length < 2) { section.hidden = true; return; }
        section.hidden = false;
        var sets = state.goals.map(subjectSets).filter(Boolean);
        var rows = buildMatrix();
        var thead = el('thead', {}, [el('tr', {}, [el('th', { text: '과목' })].concat(sets.map(function (s, i) {
            return el('th', { text: (i + 1) + '지망 ' + s.university.short });
        })))]);
        var tbody = el('tbody');
        rows.forEach(function (row) {
            var tr = el('tr', {}, [el('th', { text: row.name, scope: 'row' })]);
            row.marks.forEach(function (m) {
                var text = m === 'core' ? '핵심' : m === 'rec' ? '권장' : m === 'choice' ? '택일' : '—';
                tr.appendChild(el('td', { class: 'mark ' + m, text: text }));
            });
            tbody.appendChild(tr);
        });
        table.appendChild(thead);
        table.appendChild(tbody);
    }

    /* ---------- 화면: 과목 로드맵 ---------- */
    function renderTypeChips() {
        var box = document.getElementById('typeChips');
        if (!box || !state.curriculum) return;
        clear(box);
        state.curriculum.types && Object.keys(state.curriculum.types).forEach(function (t) {
            var b = el('button', {
                type: 'button', class: 'chip' + (state.view.type === t ? ' on' : ''), 'aria-pressed': state.view.type === t ? 'true' : 'false',
                onclick: function () { state.view.type = t; saveStore(); renderTypeChips(); renderAreaChips(); renderRoadmap(); }
            }, [t + ' ' + (state.curriculum.counts[t] || 0)]);
            box.appendChild(b);
        });
    }

    function areasInType() {
        var set = new Set();
        (state.curriculum.subjects || []).forEach(function (s) { if (s.type === state.view.type) set.add(s.area); });
        return Array.from(set);
    }

    function renderAreaChips() {
        var box = document.getElementById('areaChips');
        if (!box || !state.curriculum) return;
        clear(box);
        var areas = ['all'].concat(areasInType());
        areas.forEach(function (a) {
            var label = a === 'all' ? '모든 교과' : a.replace('(역사/도덕 포함)', '');
            var b = el('button', {
                type: 'button', class: 'chip small' + (state.view.area === a ? ' on' : ''), 'aria-pressed': state.view.area === a ? 'true' : 'false',
                onclick: function () { state.view.area = a; saveStore(); renderAreaChips(); renderRoadmap(); }
            }, [label]);
            box.appendChild(b);
        });
    }

    function renderRoadmap() {
        var grid = document.getElementById('subjectGrid');
        if (!grid || !state.curriculum) return;
        var goalMap = goalSubjectMap();
        var subjects = (state.curriculum.subjects || []).filter(function (s) {
            if (s.type !== state.view.type) return false;
            if (state.view.area !== 'all' && s.area !== state.view.area) return false;
            if (state.view.onlyGoal && !goalMap.has(s.name)) return false;
            return true;
        });
        clear(grid);
        if (!subjects.length) {
            grid.appendChild(el('p', { class: 'empty', text: '조건에 맞는 과목이 없습니다.' }));
        }
        subjects.forEach(function (s) {
            grid.appendChild(renderSubjectCard(s, goalMap.get(s.name)));
        });
        renderRoadmapSummary(goalMap);
    }

    function renderRoadmapSummary(goalMap) {
        var box = document.getElementById('roadmapSummary');
        if (!box) return;
        clear(box);
        var p = state.progress;
        var taken = 0, shared = 0;
        Object.keys(p).forEach(function (k) {
            if (p[k] && p[k].taken) taken++;
            if (p[k] && p[k].shared) shared++;
        });
        box.appendChild(el('p', { text: '지망 과목 ' + goalMap.size + '개 · 이수 ' + taken + '과목 · 공동교육과정 ' + shared + '과목' }));
    }

    function isNoRank(name) {
        var list = (state.curriculum && state.curriculum.gradeScale && state.curriculum.gradeScale.noRank)
            ? state.curriculum.gradeScale.noRank.subjects : [];
        return list.indexOf(name) >= 0;
    }

    function renderSubjectCard(s, goalFlag) {
        var st = state.progress[s.name] || {};
        var noRank = isNoRank(s.name);
        var cls = 'subject' + (goalFlag && goalFlag.core ? ' is-core' : goalFlag ? ' is-rec' : '') +
            (st.taken ? ' taken' : '') + (noRank ? ' no-rank' : '');
        var card = el('article', { class: cls });
        var top = el('div', { class: 'subject-top' }, [
            el('h3', { text: s.name }),
            el('span', { class: 'subj-type', text: s.type })
        ]);
        card.appendChild(top);
        var gradeText = noRank ? s.grade.replace(' · 석차 미산출', '') : s.grade;
        card.appendChild(el('p', { class: 'subject-meta', text: s.area.replace('(역사/도덕 포함)', '') + ' · ' + gradeText + (s.csat === '출제' ? ' · 수능 출제' : s.csat === '선택과목' ? ' · 수능 선택' : '') }));
        if (noRank) card.appendChild(el('p', { class: 'no-rank-tag', text: '석차등급 미산출 (성취도만)' }));
        if (goalFlag) {
            card.appendChild(el('p', {
                class: 'subject-goal',
                text: goalFlag.core ? '내 지망 핵심 과목' : goalFlag.rec ? '내 지망 권장 과목' : '지망 택일 과목'
            }));
        }
        var actions = el('div', { class: 'subject-actions' });
        actions.appendChild(checkButton('이수', st.taken, function () {
            state.progress[s.name] = Object.assign({}, st, { taken: !st.taken });
            saveStore(); renderRoadmap();
        }));
        actions.appendChild(checkButton('미개설', st.notOffered, function () {
            state.progress[s.name] = Object.assign({}, st, { notOffered: !st.notOffered });
            saveStore(); renderRoadmap();
        }));
        if (st.notOffered) {
            actions.appendChild(checkButton('공동교육과정', st.shared, function () {
                state.progress[s.name] = Object.assign({}, st, { shared: !st.shared });
                saveStore(); renderRoadmap();
            }, 'shared'));
        }
        card.appendChild(actions);
        return card;
    }

    function checkButton(label, on, handler, extra) {
        return el('button', {
            type: 'button', class: 'check' + (on ? ' on' : '') + (extra ? ' ' + extra : ''),
            'aria-pressed': on ? 'true' : 'false', onclick: handler
        }, [label]);
    }

    /* ---------- 화면: 마일스톤 ---------- */
    function renderMilestones() {
        var list = document.getElementById('semesterList');
        if (!list || !state.data || !state.data.milestones) return;
        clear(list);
        var ms = state.data.milestones;
        ms.semesters.forEach(function (sem, idx) {
            var items = sem.items.map(function (item) { return Object.assign({ sem: sem.id }, item); })
                .concat((state.custom[sem.id] || []).map(function (item) { return Object.assign({ sem: sem.id, custom: true }, item); }));
            var done = items.filter(function (i) { return state.checked[i.id]; }).length;
            var card = el('section', { class: 'sem' + (idx === 0 ? ' current' : '') });
            card.appendChild(el('div', { class: 'sem-head' }, [
                el('div', {}, [
                    el('h3', { text: sem.label }),
                    el('p', { class: 'sem-theme', text: sem.theme })
                ]),
                el('span', { class: 'sem-count', text: done + '/' + items.length })
            ]));
            var ul = el('ul', { class: 'milestones' });
            items.forEach(function (item) {
                var li = el('li', { class: 'milestone' + (state.checked[item.id] ? ' done' : '') });
                var label = el('label', {}, [
                    el('input', {
                        type: 'checkbox', checked: !!state.checked[item.id],
                        onchange: function (e) {
                            if (e.target.checked) state.checked[item.id] = true; else delete state.checked[item.id];
                            saveStore(); renderMilestones();
                        }
                    }),
                    el('span', { class: 'm-title', text: item.title }),
                    el('span', { class: 'm-tag', text: item.tag })
                ]);
                li.appendChild(label);
                if (item.detail) li.appendChild(el('p', { class: 'm-detail', text: item.detail }));
                if (item.custom) {
                    li.appendChild(el('button', {
                        type: 'button', class: 'mini x', 'aria-label': '내 항목 지우기',
                        onclick: function () {
                            state.custom[sem.id] = (state.custom[sem.id] || []).filter(function (x) { return x.id !== item.id; });
                            delete state.checked[item.id];
                            saveStore(); renderMilestones();
                        }
                    }, ['지우기']));
                }
                ul.appendChild(li);
            });
            card.appendChild(ul);
            var form = el('form', { class: 'add-item' }, [
                el('input', { type: 'text', placeholder: '내 항목 추가 (예: 물리학 세특 보고서 마무리)', 'aria-label': sem.label + ' 항목 추가' }),
                el('button', { type: 'submit', class: 'mini' }, ['추가'])
            ]);
            form.addEventListener('submit', function (e) {
                e.preventDefault();
                var input = form.querySelector('input');
                var text = input.value.trim();
                if (!text) return;
                state.custom[sem.id] = state.custom[sem.id] || [];
                state.custom[sem.id].push({ id: 'c-' + sem.id + '-' + Date.now(), title: text });
                input.value = '';
                saveStore(); renderMilestones();
            });
            card.appendChild(form);
            list.appendChild(card);
        });
        var rate = progressRate();
        var pct = document.getElementById('progressPct');
        var bar = document.getElementById('progressBar');
        var detail = document.getElementById('progressDetail');
        if (pct) pct.textContent = rate.pct + '%';
        if (bar) { bar.style.width = rate.pct + '%'; bar.parentElement.setAttribute('aria-valuenow', String(rate.pct)); }
        if (detail) detail.textContent = rate.done + '/' + rate.total + '개 완료';
    }

    /* ---------- 화면: 데이터 ---------- */
    function renderData() {
        var box = document.getElementById('coverageBox');
        var src = document.getElementById('sourceList');
        if (!box || !state.data) return;
        clear(box);
        var c = state.data.coverage;
        var stats = [
            ['대학', c.universities + '곳'],
            ['모집단위', c.units + '개'],
            ['과목이 적힌 모집단위', c.unitsWithSubjects + '개'],
            ['과목 이름', c.subjectsNamed + '종'],
            ['권역', c.regions + '개'],
            ['데이터 버전', 'v' + state.data.dataVersion + ' (' + state.data.lastUpdated + ')']
        ];
        var grid = el('div', { class: 'stat-grid' });
        stats.forEach(function (s) {
            grid.appendChild(el('div', { class: 'stat' }, [
                el('span', { class: 'stat-k', text: s[0] }),
                el('strong', { class: 'stat-v', text: s[1] })
            ]));
        });
        box.appendChild(grid);

        var statusLabel = { official: '대교협 취합본', 'official-direct': '대학 입학처 원문', no_spec: '별도 지정 없음', unverified: '자료 미확인' };
        var legend = el('p', { class: 'status-legend' });
        Object.keys(c.byStatus).forEach(function (k) {
            legend.appendChild(el('span', { class: 'badge', text: (statusLabel[k] || k) + ' ' + c.byStatus[k] + '곳' }));
        });
        box.appendChild(legend);

        var table = el('table', { class: 'coverage-table' }, [
            el('thead', {}, [el('tr', {}, [el('th', { text: '권역' }), el('th', { text: '대학' }), el('th', { text: '모집단위' }), el('th', { text: '지역' })])])
        ]);
        var tb = el('tbody');
        state.data.regions.forEach(function (r) {
            tb.appendChild(el('tr', {}, [
                el('th', { text: r.name, scope: 'row' }),
                el('td', { text: String(r.universityCount) }),
                el('td', { text: String(r.unitCount) }),
                el('td', { text: (r.areas || []).join('·') })
            ]));
        });
        table.appendChild(tb);
        box.appendChild(el('div', { class: 'table-scroll' }, [table]));

        var unverified = [];
        state.data.regions.forEach(function (r) {
            r.universities.forEach(function (u) { if (u.status === 'unverified') unverified.push(u.short); });
        });
        if (unverified.length) {
            box.appendChild(el('p', { class: 'note', text: '자료 미확인 대학(' + unverified.length + '곳): ' + unverified.join(', ') + ' — 입학처 공지를 확인한 뒤 추가할 수 있습니다.' }));
        }

        if (src) {
            clear(src);
            src.appendChild(el('h3', { text: '출처' }));
            var ul = el('ul', { class: 'source-list' });
            (state.data.sources || []).forEach(function (s) {
                var li = el('li', {}, [
                    el('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer', text: s.title }),
                    el('span', { class: 'src-meta', text: ' · ' + s.publisher + (s.publishedAt ? ' · ' + s.publishedAt : '') })
                ]);
                ul.appendChild(li);
            });
            src.appendChild(ul);
            src.appendChild(el('p', { class: 'note', text: '모든 권장과목은 위 자료에서 옮겼습니다. 자료에 없는 대학의 과목은 비워 두었습니다.' }));
        }
    }

    /* ---------- 탭 ---------- */
    function setupTabs() {
        var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
        if (!tabs.length) return;
        function select(panel, keepHash) {
            tabs.forEach(function (t) {
                var on = t.dataset.panel === panel;
                t.setAttribute('aria-selected', on ? 'true' : 'false');
                var p = document.getElementById('panel-' + t.dataset.panel);
                if (p) p.hidden = !on;
            });
            if (!keepHash && panel !== 'goals' && history.replaceState) {
                history.replaceState(null, '', '#' + panel);
            } else if (!keepHash && panel === 'goals' && history.replaceState) {
                history.replaceState(null, '', location.pathname + location.search);
            }
        }
        tabs.forEach(function (t) {
            t.addEventListener('click', function () { select(t.dataset.panel); });
            t.addEventListener('keydown', function (e) {
                var i = tabs.indexOf(t);
                if (e.key === 'ArrowRight') { var n = tabs[(i + 1) % tabs.length]; n.focus(); n.click(); }
                if (e.key === 'ArrowLeft') { var p = tabs[(i - 1 + tabs.length) % tabs.length]; p.focus(); p.click(); }
            });
        });
        var fromHash = (location.hash || '').replace('#', '');
        var valid = tabs.map(function (t) { return t.dataset.panel; });
        select(valid.indexOf(fromHash) >= 0 ? fromHash : 'goals', true);
        window.addEventListener('hashchange', function () {
            var h = (location.hash || '').replace('#', '');
            if (valid.indexOf(h) >= 0) select(h, true);
        });
    }

    function registerServiceWorker() {
        if (!('serviceWorker' in navigator)) return;
        if (location.protocol === 'file:') return;
        window.addEventListener('load', function () {
            navigator.serviceWorker.register('sw.js').catch(function () { /* 오프라인 기능만 빠진다 */ });
        });
    }

    /* ---------- 시작 ---------- */
    function fetchJSON(path) {
        return fetch(path, { cache: 'no-cache' }).then(function (r) {
            if (!r.ok) throw new Error(path + ' ' + r.status);
            return r.json();
        });
    }

    function init() {
        if (!document.getElementById('pickerList')) return; // 테스트 페이지에서는 API만 쓴다
        loadStore();
        setupTabs();
        registerServiceWorker();
        Promise.all([
            fetchJSON('data/universities.json'),
            fetchJSON('data/curriculum.json'),
            fetchJSON('data/policy.json'),
            fetchJSON('data/meta.json')
        ]).then(function (res) {
            state.data = res[0];
            state.curriculum = res[1];
            state.policy = res[2];
            state.meta = res[3];
            renderHeader();
            renderRegionChips();
            renderPicker();
            renderGoals();
            renderTypeChips();
            renderAreaChips();
            renderRoadmap();
            renderMilestones();
            renderData();

            var search = document.getElementById('searchInput');
            var timer;
            search.addEventListener('input', function (e) {
                clearTimeout(timer);
                var v = e.target.value;
                timer = setTimeout(function () { state.query = v; renderPicker(); }, 120);
            });
            document.getElementById('searchClear').addEventListener('click', function () {
                search.value = ''; state.query = ''; renderPicker(); search.focus();
            });
            document.getElementById('clearGoals').addEventListener('click', function () {
                state.goals = []; saveStore(); renderGoals(); renderPicker();
            });
            document.getElementById('onlyGoal').addEventListener('change', function (e) {
                state.view.onlyGoal = e.target.checked; saveStore(); renderRoadmap();
            });
            document.getElementById('onlyGoal').checked = !!state.view.onlyGoal;
            document.getElementById('resetMilestones').addEventListener('click', function () {
                state.checked = {}; saveStore(); renderMilestones();
            });
        }).catch(function (err) {
            var box = document.getElementById('pickerList');
            if (box) box.innerHTML = '<p class="empty">데이터를 불러오지 못했습니다. 새로고침해 주세요. (' + err.message + ')</p>';
        });
    }

    /* 테스트에서 쓰는 공개 API */
    window.MyGoal = {
        state: state,
        normName: normName,
        subjectSets: subjectSets,
        intersect: intersect,
        buildMatrix: buildMatrix,
        goalSubjectMap: goalSubjectMap,
        progressRate: progressRate,
        allMilestones: allMilestones,
        findUniversity: findUniversity,
        findUnit: findUnit,
        MAX_GOALS: MAX_GOALS
    };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
