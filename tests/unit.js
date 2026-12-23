/* MyGoal 단위 테스트 — app.js 의 window.MyGoal API 만 검사한다.
   결과: window.__UNIT__ = [{name, ok, msg}] */
(function () {
    'use strict';

    var results = [];

    function t(name, fn) {
        try {
            fn();
            results.push({ name: name, ok: true, msg: '' });
        } catch (e) {
            results.push({ name: name, ok: false, msg: String(e && e.message ? e.message : e) });
        }
    }

    function eq(actual, expected, label) {
        var a = JSON.stringify(actual), b = JSON.stringify(expected);
        if (a !== b) throw new Error((label || '') + ' 기대 ' + b + ' · 실제 ' + a);
    }

    function ok(cond, label) {
        if (!cond) throw new Error(label || '조건 실패');
    }

    function find(univId, unitName) {
        var u = MyGoal.findUniversity(univId);
        if (!u) throw new Error('대학 없음 ' + univId);
        var unit = u.units.filter(function (x) { return x.name === unitName; })[0];
        if (!unit) throw new Error('모집단위 없음 ' + unitName);
        return { univId: u.id, unitId: unit.id, unit: unit };
    }

    Promise.all([
        fetch('../data/universities.json').then(function (r) { return r.json(); }),
        fetch('../data/curriculum.json').then(function (r) { return r.json(); }),
        fetch('../data/meta.json').then(function (r) { return r.json(); })
    ]).then(function (res) {
        var data = res[0], curriculum = res[1], meta = res[2];
        MyGoal.state.data = data;
        MyGoal.state.curriculum = curriculum;
        MyGoal.state.meta = meta;
        MyGoal.state.goals = [];
        MyGoal.state.progress = {};
        MyGoal.state.checked = {};
        MyGoal.state.custom = {};

        t('데이터 규모: 대학·모집단위 수가 meta 와 일치', function () {
            var count = 0;
            data.regions.forEach(function (r) { count += r.universities.length; });
            eq(count, meta.coverage.universities, '대학 수');
            ok(meta.coverage.units > 1000, '모집단위 수');
        });

        t('과목 이름 정규화: 로마숫자·공백', function () {
            eq(MyGoal.normName('미적분II'), MyGoal.normName('미적분Ⅱ'));
            eq(MyGoal.normName(' 확률과  통계 '), MyGoal.normName('확률과 통계'));
        });

        t('교육과정 카탈로그: 보통교과 155과목 · 사회·과학 융합선택 9과목 석차 미산출', function () {
            eq(curriculum.counts.total, 155);
            eq(curriculum.gradeScale.noRank.subjects.length, 9);
        });

        t('모집단위 과목 묶음: 서울대 컴퓨터공학부', function () {
            var g = find('snu', '컴퓨터공학부');
            var set = MyGoal.subjectSets({ univId: g.univId, unitId: g.unitId });
            ok(set.rec.has('기하') && set.rec.has('미적분Ⅱ'), '권장 과목에 기하·미적분Ⅱ');
            ok(set.areas.has('과학'), '교과(군) 과학');
            ok(set.core.size === 0, '핵심 칸은 비어 있어야 한다');
            ok(g.unit.note.indexOf('3과목 이상') >= 0, '조건 문장 유지');
        });

        t('모집단위 과목 묶음: 연세대는 권장 한 단계', function () {
            var g = find('yonsei', '컴퓨터과학과');
            var set = MyGoal.subjectSets({ univId: g.univId, unitId: g.unitId });
            eq(set.core.size, 0, '핵심 없음');
            ok(set.rec.has('기하') && set.rec.has('미적분Ⅱ'), '권장에 기하·미적분Ⅱ');
        });

        t('지망 3곳 교집합: 기하·미적분Ⅱ', function () {
            var picks = [find('snu', '컴퓨터공학부'), find('korea', '컴퓨터학과'), find('yonsei', '컴퓨터과학과')];
            MyGoal.state.goals = picks.map(function (p) { return { univId: p.univId, unitId: p.unitId }; });
            var r = MyGoal.intersect();
            var names = r.common.map(function (c) { return c.name; }).sort();
            eq(names, ['기하', '미적분Ⅱ']);
            eq(r.coreAll.length, 0, '세 대학 모두 핵심으로 둔 과목은 없음');
            eq(r.empty, false);
        });

        t('지망 1곳이면 교집합 안내만 하고 과목은 그대로', function () {
            var g = find('snu', '컴퓨터공학부');
            MyGoal.state.goals = [{ univId: g.univId, unitId: g.unitId }];
            var r = MyGoal.intersect();
            eq(r.empty, false);
            ok(r.common.length >= 2, '한 곳이면 그 지망 과목이 모두 나온다');
        });

        t('겹치지 않는 지망: 교집합 0개', function () {
            var a = find('snu', '국어국문학과');
            var b = find('korea', '컴퓨터학과');
            MyGoal.state.goals = [
                { univId: a.univId, unitId: a.unitId },
                { univId: b.univId, unitId: b.unitId }
            ];
            var r = MyGoal.intersect();
            eq(r.common.length, 0, '공통 과목 없음');
        });

        t('비교표: 과목별 핵심/권장 표시', function () {
            var picks = [find('snu', '컴퓨터공학부'), find('yonsei', '컴퓨터과학과')];
            MyGoal.state.goals = picks.map(function (p) { return { univId: p.univId, unitId: p.unitId }; });
            var rows = MyGoal.buildMatrix();
            var gi = rows.filter(function (r) { return r.name === '기하'; })[0];
            eq(gi.marks, ['rec', 'rec'], '두 지망 모두 권장');
            eq(gi.coreCount, 0);
            eq(rows[0].name, '기하', '핵심 수가 많은 순으로 정렬');
        });

        t('택일 조건 from 목록이 교집합에 포함된다', function () {
            var g = find('yonsei', '치의예과');
            var set = MyGoal.subjectSets({ univId: g.univId, unitId: g.unitId });
            var choices = set.recChoices.concat(set.coreChoices);
            ok(choices.length === 1, '택1 조건 1개');
            eq(choices[0].pick, 1);
            eq(choices[0].from.length, 3);
            ok(set.all.has('물리학'), '택일 후보도 all 에 포함');
        });

        t('지망 과목 지도: 과목 → 핵심/권장 표시', function () {
            var picks = [find('snu', '컴퓨터공학부'), find('yonsei', '컴퓨터과학과')];
            MyGoal.state.goals = picks.map(function (p) { return { univId: p.univId, unitId: p.unitId }; });
            var map = MyGoal.goalSubjectMap();
            ok(map.has('기하') && map.has('미적분Ⅱ'), '지도에 기하·미적분Ⅱ');
            eq(map.get('기하').rec, true);
        });

        t('마일스톤 진행률: 기본 38개', function () {
            MyGoal.state.checked = {};
            var r = MyGoal.progressRate();
            eq(r.total, 38);
            eq(r.pct, 0);
            MyGoal.state.checked[MyGoal.allMilestones()[0].id] = true;
            r = MyGoal.progressRate();
            eq(r.done, 1);
            ok(r.pct > 0, '진행률 증가');
        });

        t('내 마일스톤 항목이 진행률에 들어간다', function () {
            MyGoal.state.checked = {};
            MyGoal.state.custom = { 'g1-1': [{ id: 'c-test', title: '내 항목' }] };
            eq(MyGoal.allMilestones().length, 39);
            MyGoal.state.custom = {};
        });

        t('별도 지정 없음 대학은 과목이 비어 있다', function () {
            var u = MyGoal.findUniversity('kaist');
            ok(u && u.status === 'no_spec', 'KAIST 는 별도 지정 없음');
            eq(u.units.length, 2, '무학과·반도체시스템공학과');
            ok(u.units.every(function (x) {
                return x.core.subjects.length === 0 && x.recommended.subjects.length === 0;
            }), '과목은 비어 있음(지어내지 않음)');
        });

        t('지망은 최대 3곳', function () {
            eq(MyGoal.MAX_GOALS, 3);
        });

        var failed = results.filter(function (r) { return !r.ok; });
        var out = document.getElementById('out');
        out.innerHTML = results.map(function (r) {
            return '<span class="' + (r.ok ? 'ok' : 'fail') + '">' + (r.ok ? 'PASS ' : 'FAIL ') + r.name +
                (r.ok ? '' : ' — ' + r.msg) + '</span>';
        }).join('\n') + '\n\n' + (results.length - failed.length) + '/' + results.length + ' 통과';
        window.__UNIT__ = results;
    }).catch(function (e) {
        window.__UNIT__ = [{ name: '데이터 로드', ok: false, msg: String(e) }];
        document.getElementById('out').textContent = 'FAIL 데이터 로드: ' + e;
    });
})();
