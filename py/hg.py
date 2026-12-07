# -*- coding: utf-8 -*-
import html as html_lib
import json
import re
import time
import requests
from urllib.parse import quote, urlencode
from base.spider import Spider

try:
    from Crypto.Cipher import AES as _CryptoAES
except Exception:
    _CryptoAES = None

try:
    from cryptography.hazmat.primitives.ciphers import Cipher as _Ciph, algorithms as _Algo, modes as _Modes
except Exception:
    _Ciph = None


_IMG_KEY = bytes(int(x) for x in '102_53_100_57_54_53_100_102_55_53_51_51_54_50_55_48'.split('_'))
_IMG_IV = bytes(int(x) for x in '57_55_98_54_48_51_57_52_97_98_99_50_102_98_101_49'.split('_'))


def _aes_cbc_decrypt(data):
    aligned = len(data) - (len(data) % 16)
    if aligned <= 0:
        return data
    buf = data[:aligned]
    if _CryptoAES is not None:
        return _CryptoAES.new(_IMG_KEY, _CryptoAES.MODE_CBC, _IMG_IV).decrypt(buf)
    if _Ciph is not None:
        dec = _Ciph(_Algo.AES(_IMG_KEY), _Modes.CBC(_IMG_IV)).decryptor()
        return dec.update(buf) + dec.finalize()
    return data


def _detect_mime(data):
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data.startswith(b'\x89PNG'):
        return 'image/png'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return 'image/webp'
    if data.startswith(b'GIF8'):
        return 'image/gif'
    return ''


class Spider(Spider):
    def getName(self):
        return 'HG短剧'

    def init(self, extend=""):
        self.default_hosts = ['https://hgaihub.com']
        self.nav_urls = ['https://hgdja1.com/', 'https://hgdju.com/homeward']
        self.ua = (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36'
        )
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': self.ua})
        self.timeout = 15
        self.cached_host = ''
        self.cached_at = 0.0
        self.host_ttl = 1800.0

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _clean(self, text):
        text = re.sub(r'<[^>]*>', ' ', text or '')
        return re.sub(r'\s+', ' ', html_lib.unescape(text)).strip()

    def _proxy_pic(self, raw_pic):
        if not raw_pic:
            return ''
        if hasattr(self, 'proxyUrl'):
            try:
                return self.proxyUrl({'url': raw_pic})
            except Exception:
                pass
        if hasattr(self, 'getProxyUrl'):
            try:
                proxy = (self.getProxyUrl() or '').strip()
                if proxy:
                    sep = '&' if '?' in proxy else '?'
                    return f"{proxy}{sep}{urlencode({'url': raw_pic})}"
            except Exception:
                pass
        return raw_pic

    def _validate_host(self, cand):
        try:
            resp = self.session.get(f"{cand}/ai-duanju/", headers={'Referer': f"{cand}/"}, timeout=10)
            if resp.status_code < 400 and 'hg-drama-card' in resp.text:
                return True
        except Exception:
            pass
        return False

    def _get_host(self, force=False):
        now = time.time()
        if not force and self.cached_host and (now - self.cached_at) < self.host_ttl:
            return self.cached_host

        candidates = list(self.default_hosts)
        seen = set(candidates)
        for nav in self.nav_urls:
            try:
                resp = self.session.get(nav, headers={'Referer': nav}, timeout=10, allow_redirects=True)
                for u in [resp.url] + re.findall(r'https?://[^\s"\'<>\\]+', resp.text):
                    m = re.match(r'^https?://[^/\s"\'<>]+', u.strip(), re.I)
                    if m:
                        cand = re.sub(r'^http:', 'https:', m.group(0).rstrip('/'), flags=re.I)
                        if cand not in seen:
                            seen.add(cand)
                            candidates.append(cand)
            except Exception:
                pass

        for cand in candidates:
            if self._validate_host(cand):
                self.cached_host = cand
                self.cached_at = now
                return cand
        return self.default_hosts[0]

    def _fetch_html(self, path):
        host = self._get_host()
        url = f"{host}{path}"
        try:
            resp = self.session.get(url, headers={'Referer': f"{host}/"}, timeout=self.timeout)
            if resp.status_code < 400 and (
                'hg-drama-card' in resp.text
                or 'hg-rank-item' in resp.text
                or 'hg-topic-card' in resp.text
                or 'videoInitialData' in resp.text
            ):
                return resp.text, host
        except Exception:
            pass
        host = self._get_host(force=True)
        try:
            resp = self.session.get(f"{host}{path}", headers={'Referer': f"{host}/"}, timeout=self.timeout)
            if resp.status_code < 400:
                return resp.text, host
        except Exception:
            pass
        return '', host

    def _main_section(self, html):
        idx = html.find('<main')
        body = html[idx:] if idx > 0 else html
        m_active = re.search(r'<div\s+class="[^"]*hg-card-grid[^"]*is-active[^"]*"[^>]*>', body)
        if m_active:
            start = m_active.start()
            m_next_grid = re.search(r'<div\s+class="[^"]*hg-card-grid[^"]*"[^>]*>', body[m_active.end():])
            end = m_active.end() + m_next_grid.start() if m_next_grid else len(body)
            return body[start:end]
        return body

    def _extract_pic(self, seg, host):
        m_pic = re.search(r'data-src="([^"]+)"', seg)
        if not m_pic:
            m_pic = re.search(r'<img[^>]+src="([^"]+)"', seg)
        if not m_pic:
            return ''
        raw_pic = html_lib.unescape(m_pic.group(1).strip())
        if 'cover-placeholder' in raw_pic or 'esc(' in raw_pic:
            return ''
        full_pic = raw_pic if raw_pic.startswith('http') else f"{host}{raw_pic}"
        return self._proxy_pic(full_pic)

    def _parse_topics(self, html, host):
        body = self._main_section(html)
        segments = re.split(r'<a\s+class="hg-topic-card"[^>]*href="/topics/([^/"\'>]+)/"[^>]*>', body)
        vods = []
        seen = set()
        for i in range(1, len(segments) - 1, 2):
            slug = segments[i].strip()
            seg = segments[i + 1]
            if not slug or slug in seen or slug == 'page':
                continue
            m_title = re.search(r'class="hg-topic-card__title"[^>]*>(.*?)</h3>', seg, re.S)
            if not m_title:
                m_title = re.search(r'<img[^>]+alt="([^"]+)"', seg)
            title = self._clean(m_title.group(1)) if m_title else slug
            m_desc = re.search(r'class="hg-topic-card__desc"[^>]*>(.*?)</p>', seg, re.S)
            remarks = self._clean(m_desc.group(1))[:20] if m_desc else '专题'
            pic = self._extract_pic(seg, host)
            seen.add(slug)
            vods.append({
                'vod_id': f"topic:{slug}",
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': remarks,
                'vod_tag': 'folder',
            })
        return vods

    def _parse_cards(self, html, host):
        body = self._main_section(html)
        if 'hg-drama-card' in body:
            segments = re.split(r'<div\s+class="hg-drama-card"[^>]*>', body)
        elif 'hg-rank-item' in body:
            segments = re.split(r'<div\s+[^>]*class="[^"]*hg-rank-item[^"]*"[^>]*>', body)
        else:
            segments = []

        vods = []
        seen = set()
        for seg in segments[1:]:
            m_id = re.search(r'href="/video/(\d+)/"', seg)
            if not m_id:
                continue
            vid = m_id.group(1)
            if vid in seen:
                continue

            m_title = re.search(r'<img[^>]+alt="([^"]+)"', seg)
            if not m_title:
                m_title = re.search(r'class="hg-drama-card__title"[^>]*>.*?<a[^>]*>(.*?)</a>', seg, re.S)
            title = self._clean(m_title.group(1)) if m_title else ''
            if not title:
                continue

            pic = self._extract_pic(seg, host)

            m_ep = re.search(r'class="hg-drama-card__episode"[^>]*>(.*?)</span>', seg, re.S)
            remarks = self._clean(m_ep.group(1)) if m_ep else ''
            if not remarks:
                m_rank = re.search(r'class="hg-rank-num[^"]*"[^>]*>(.*?)</span>', seg, re.S)
                if m_rank:
                    remarks = f"TOP {self._clean(m_rank.group(1))}"

            seen.add(vid)
            vods.append({
                'vod_id': vid,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': remarks,
            })
        return vods

    def homeContent(self, filter):
        classes = [
            {'type_id': 'ai-yuanchuang', 'type_name': 'AI 原创'},
            {'type_id': 'ai-duanju', 'type_name': 'AI 短剧'},
            {'type_id': 'ai-manju', 'type_name': 'AI 漫剧'},
            {'type_id': 'ranks/potential', 'type_name': '潜力榜'},
            {'type_id': 'ranks/recommend', 'type_name': '推荐榜'},
            {'type_id': 'ranks/hot', 'type_name': '热榜'},
            {'type_id': 'topics', 'type_name': '专题'},
        ]
        return {'class': classes}

    def homeVideoContent(self):
        res = self.categoryContent('ranks/recommend', '1', False, {})
        return {'list': res.get('list', [])[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        if tid == 'topics':
            path = '/topics/' if page <= 1 else f"/topics/page/{page}/"
            html, host = self._fetch_html(path)
            vods = self._parse_topics(html, host) if html else []
            has_next = bool(html and (re.search(r'<link\s+rel="next"\s+href="[^"]+"', html) or f"/topics/page/{page + 1}/" in html))
            return {
                'page': page,
                'pagecount': page + 1 if has_next else page,
                'limit': len(vods) or 20,
                'total': 9999 if has_next else len(vods),
                'list': vods,
            }

        if tid.startswith('topic:'):
            slug = tid.split(':', 1)[1]
            path = f"/topics/{slug}/" if page <= 1 else f"/topics/{slug}/{page}/"
            html, host = self._fetch_html(path)
            vods = self._parse_cards(html, host) if html else []
            has_next = bool(html and re.search(r'<link\s+rel="next"\s+href="[^"]+"', html))
            return {
                'page': page,
                'pagecount': page + 1 if has_next else page,
                'limit': len(vods) or 24,
                'total': (page + 1) * (len(vods) or 24) if has_next else len(vods),
                'list': vods,
            }

        if tid.startswith('ranks/'):
            if page > 1:
                return {'page': page, 'pagecount': 1, 'limit': 20, 'total': 0, 'list': []}
            path = f"/{tid}/"
            html, host = self._fetch_html(path)
            vods = self._parse_cards(html, host) if html else []
            return {
                'page': 1,
                'pagecount': 1,
                'limit': len(vods) or 20,
                'total': len(vods),
                'list': vods,
            }

        path = f"/{tid}/" if page <= 1 else f"/{tid}/{page}/"
        html, host = self._fetch_html(path)
        vods = self._parse_cards(html, host) if html else []
        has_next = bool(html and re.search(r'<link\s+rel="next"\s+href="[^"]+"', html))
        return {
            'page': page,
            'pagecount': page + 1 if has_next else page,
            'limit': len(vods) or 30,
            'total': (page + 1) * (len(vods) or 30) if has_next else len(vods),
            'list': vods,
        }

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        vid = str(ids[0]).strip()
        html, host = self._fetch_html(f"/video/{vid}/")
        if not html:
            return {'list': []}

        title = vid
        raw_pic = ''
        desc = ''
        ep_nums = []

        m_data = re.search(r'<script[^>]*id="videoInitialData"[^>]*>([\s\S]*?)</script>', html)
        if m_data:
            try:
                data = json.loads(m_data.group(1))
                title = data.get('title') or title
                raw_pic = data.get('coverSrc') or data.get('posterSrc') or ''
                desc = data.get('description') or ''
                t_eps = data.get('trackingEpisodes') or {}
                if isinstance(t_eps, dict):
                    ep_nums = sorted({
                        int(k) for k in t_eps.keys() if str(k).isdigit() and int(k) > 0
                    })
            except Exception:
                pass

        if not ep_nums:
            ep_nums = sorted({
                int(n) for n in re.findall(rf'/video/{re.escape(vid)}/ep-(\d+)/', html)
                if 0 < int(n) <= 9999
            })
        if not ep_nums:
            ep_nums = [1]

        play_items = [f"第{n}集${vid}/{n}" for n in ep_nums]
        vod = {
            'vod_id': vid,
            'vod_name': title,
            'vod_pic': self._proxy_pic(raw_pic),
            'vod_remarks': f"共{len(ep_nums)}集",
            'vod_content': desc,
            'vod_play_from': 'HG短剧',
            'vod_play_url': '#'.join(play_items),
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        q = quote(key or '')
        path = f"/search/?q={q}" if page <= 1 else f"/search/?q={q}&page={page}"
        html, host = self._fetch_html(path)
        return {'list': self._parse_cards(html, host) if html else []}

    def playerContent(self, flag, id, vipFlags):
        host = self._get_host()
        parts = str(id).split('/', 1)
        vid = parts[0]
        ep = parts[1] if len(parts) > 1 else '1'
        ref = f"{host}/video/{vid}/ep-{ep}/"
        api_url = f"{host}/api/videos/{vid}/play?ep={ep}"
        try:
            resp = self.session.get(api_url, headers={'Referer': ref}, timeout=self.timeout)
            if resp.status_code == 200:
                payload = resp.json()
                video_url = (payload.get('data') or {}).get('video_url') or ''
                if video_url:
                    return {
                        'parse': 0,
                        'url': video_url,
                        'header': {
                            'User-Agent': self.ua,
                            'Referer': ref,
                        },
                    }
        except Exception:
            pass
        return {'parse': 0, 'url': ''}

    def localProxy(self, param):
        return self.proxy(param)

    def proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                params = {}
        url = (params or {}).get('url') or ''
        if not url:
            return [404, 'text/plain', b'missing url']
        try:
            host = self._get_host()
            resp = self.session.get(url, headers={'Referer': f"{host}/"}, timeout=self.timeout)
            if resp.status_code >= 400 or not resp.content:
                return [404, 'text/plain', b'empty']
            raw = resp.content
            mime = _detect_mime(raw)
            if mime:
                return [200, mime, raw]
            dec = _aes_cbc_decrypt(raw)
            mime = _detect_mime(dec) or 'image/jpeg'
            return [200, mime, dec]
        except Exception:
            return [500, 'text/plain', b'error']
