# -*- coding: utf-8 -*-
import html as html_lib
import json
import re
import time
import requests
from urllib.parse import quote, urlparse
from base.spider import Spider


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
            if resp.status_code < 400 and ('hg-drama-card' in resp.text or 'videoInitialData' in resp.text):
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

    def _parse_cards(self, html, host):
        segments = html.split('<div class="hg-drama-card">')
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

            pic = ''
            m_pic = re.search(r'data-src="([^"]+)"', seg)
            if not m_pic:
                m_pic = re.search(r'<img[^>]+src="([^"]+)"', seg)
            if m_pic:
                raw_pic = m_pic.group(1).strip()
                if 'cover-placeholder' not in raw_pic:
                    pic = raw_pic if raw_pic.startswith('http') else f"{host}{raw_pic}"

            m_ep = re.search(r'class="hg-drama-card__episode"[^>]*>(.*?)</span>', seg, re.S)
            remarks = self._clean(m_ep.group(1)) if m_ep else ''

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
            {'type_id': 'ai-duanju', 'type_name': 'AI 短剧'},
            {'type_id': 'ai-manju', 'type_name': 'AI 漫剧'},
            {'type_id': 'ai-yuanchuang', 'type_name': 'AI 原创'},
            {'type_id': 'chigua', 'type_name': '吃瓜'},
            {'type_id': 'newest', 'type_name': '最新'},
            {'type_id': 'recommend', 'type_name': '推荐'},
            {'type_id': 'ranks/hot', 'type_name': '热榜'},
        ]
        return {'class': classes}

    def homeVideoContent(self):
        res = self.categoryContent('recommend', '1', False, {})
        return {'list': res.get('list', [])[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        if tid in ('recommend', 'newest'):
            if page > 1:
                return {'page': page, 'pagecount': 1, 'limit': 30, 'total': 0, 'list': []}
            path = f"/{tid}"
        else:
            path = f"/{tid}/" if page <= 1 else f"/{tid}/{page}/"
        html, host = self._fetch_html(path)
        vods = self._parse_cards(html, host) if html else []
        has_next = f"/{tid}/{page + 1}/" in html if html else False
        return {
            'page': page,
            'pagecount': page + 1 if has_next else page,
            'limit': len(vods) or 30,
            'total': 9999 if has_next else len(vods),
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
        pic = ''
        desc = ''
        ep_nums = []

        m_data = re.search(r'<script[^>]*id="videoInitialData"[^>]*>([\s\S]*?)</script>', html)
        if m_data:
            try:
                data = json.loads(m_data.group(1))
                title = data.get('title') or title
                pic = data.get('coverSrc') or data.get('posterSrc') or ''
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
            'vod_pic': pic,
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
