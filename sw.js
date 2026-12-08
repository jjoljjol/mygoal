/* MyGoal 서비스 워커
   - 앱 껍데기와 데이터 JSON 을 전부 미리 캐시한다(오프라인에서도 지망 비교가 열린다).
   - install 단계에서 파일마다 res.ok 를 확인하고, 실패한 파일은 건너뛴다(설치 자체는 계속).
   - fetch 는 네트워크 우선 → 실패하면 캐시 → 그래도 없으면 안내. .catch 로 항상 값을 돌려준다. */

const VERSION = 'mygoal-v2028.1.1';
const CACHE = VERSION;
const SHELL = [
    './',
    './index.html',
    './styles.css',
    './app.js',
    './docs.css',
    './guide.html',
    './privacy.html',
    './terms.html',
    './manifest.webmanifest',
    './icon.svg',
    './icon-192.png',
    './icon-512.png',
    './icon-maskable-512.png',
    './data/universities.json',
    './data/curriculum.json',
    './data/policy.json',
    './data/meta.json'
];

self.addEventListener('install', (event) => {
    event.waitUntil(
        caches
            .open(CACHE)
            .then((cache) =>
                Promise.all(
                    SHELL.map((url) =>
                        fetch(url, { cache: 'reload' })
                            .then((res) => {
                                if (res && res.ok) return cache.put(url, res);
                                return null;
                            })
                            .catch(() => null)
                    )
                )
            )
            .then(() => self.skipWaiting())
            .catch(() => self.skipWaiting())
    );
});

self.addEventListener('activate', (event) => {
    event.waitUntil(
        caches
            .keys()
            .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
            .then(() => self.clients.claim())
            .catch(() => undefined)
    );
});

self.addEventListener('fetch', (event) => {
    const request = event.request;
    if (request.method !== 'GET') return;
    const url = new URL(request.url);
    if (url.origin !== self.location.origin) return;
    if (url.pathname.endsWith('/sw.js')) return;

    event.respondWith(
        fetch(request)
            .then((response) => {
                if (response && response.ok) {
                    const copy = response.clone();
                    caches
                        .open(CACHE)
                        .then((cache) => cache.put(request, copy))
                        .catch(() => undefined);
                }
                return response;
            })
            .catch(() =>
                caches
                    .match(request)
                    .then((cached) => {
                        if (cached) return cached;
                        if (request.mode === 'navigate') return caches.match('./index.html');
                        return new Response('오프라인 상태입니다.', {
                            status: 503,
                            headers: { 'Content-Type': 'text/plain; charset=utf-8' }
                        });
                    })
                    .catch(
                        () =>
                            new Response('오프라인 상태입니다.', {
                                status: 503,
                                headers: { 'Content-Type': 'text/plain; charset=utf-8' }
                            })
                    )
            )
    );
});
