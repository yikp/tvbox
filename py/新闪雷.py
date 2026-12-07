# -*- coding: utf-8 -*-
import html as html_lib
import re
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return '新闪雷'

    def init(self, extend=""):
        self.host = 'http://114.100.48.52:18008'
        self.ip = '114.100.48.52'
        self.headers = {
            'User-Agent': (
                'Mozilla/5.0 (Linux; Android 11; TV) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
            ),
            'Referer': self.host + '/jdl/',
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.timeout = 20

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _get_html(self, url):
        try:
            resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 200:
                return resp.content.decode('gb2312', errors='ignore')
        except Exception:
            pass
        return ''

    def _fix_pic(self, src):
        src = (src or '').strip()
        if not src:
            return ''
        if src.startswith('../'):
            return f"{self.host}/{src[3:]}"
        if src.startswith('/'):
            return f"{self.host}{src}"
        if not src.startswith('http'):
            return f"{self.host}/jdl/{src}"
        return src

    def _clean_text(self, text):
        text = re.sub(r'<[^>]+>', '', text or '')
        return html_lib.unescape(text).strip()

    def _parse_list(self, html):
        vods = []
        blocks = re.findall(r'<DL>(.*?)</DL>', html, re.S | re.I)
        for block in blocks:
            if 'classid="h4"' not in block and 'classid=h4' not in block:
                continue
            m_title = re.search(
                r'<DD[^>]*classid=["\']?h4["\']?[^>]*>.*?<A[^>]*href=["\']?([^"\'>\s]+)["\']?[^>]*>(.*?)</A>',
                block, re.S | re.I
            )
            if not m_title:
                continue
            href = m_title.group(1).strip()
            name = self._clean_text(m_title.group(2))
            m_img = re.search(r'<DT>.*?<IMG[^>]*src=["\']?([^"\'>\s]+)["\']?', block, re.S | re.I)
            pic = self._fix_pic(m_img.group(1) if m_img else '')
            spans = re.findall(r'<SPAN[^>]*>(.*?)</SPAN>', block, re.S | re.I)
            remarks = self._clean_text(spans[1]) if len(spans) > 1 else ''
            vods.append({
                'vod_id': href,
                'vod_name': name,
                'vod_pic': pic,
                'vod_remarks': remarks,
            })
        return vods

    def homeContent(self, filter):
        classes = [
            {'type_id': '10', 'type_name': '电视剧'},
            {'type_id': '20', 'type_name': '大陆地区'},
            {'type_id': '21', 'type_name': '港台地区'},
            {'type_id': '22', 'type_name': '日韩地区'},
            {'type_id': '23', 'type_name': '欧美地区'},
            {'type_id': '24', 'type_name': '其他地区'},
            {'type_id': '1', 'type_name': '动作片'},
            {'type_id': '2', 'type_name': '喜剧片'},
            {'type_id': '3', 'type_name': '恐怖片'},
            {'type_id': '4', 'type_name': '科幻片'},
            {'type_id': '5', 'type_name': '战争片'},
            {'type_id': '6', 'type_name': '动画片'},
            {'type_id': '7', 'type_name': '爱情片'},
            {'type_id': '8', 'type_name': '综艺片'},
            {'type_id': '9', 'type_name': '剧情片'},
            {'type_id': '12', 'type_name': 'MTV'},
        ]
        return {'class': classes}

    def homeVideoContent(self):
        html = self._get_html(f"{self.host}/jdl/List.asp?ClassId=10&searchword=&page=1")
        return {'list': self._parse_list(html)[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        url = f"{self.host}/jdl/List.asp?ClassId={tid}&searchword=&page={page}"
        html = self._get_html(url)
        vods = self._parse_list(html)
        return {
            'page': page,
            'pagecount': page + 1 if vods else page,
            'limit': len(vods) or 20,
            'total': 9999,
            'list': vods,
        }

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        vid = ids[0]
        url = vid if vid.startswith('http') else f"{self.host}/jdl/{vid.lstrip('/')}"
        html = self._get_html(url)
        if not html:
            return {'list': []}

        m_name = re.search(r'<LI[^>]*classid=["\']?h4["\']?[^>]*>(.*?)</LI>', html, re.S | re.I)
        name = self._clean_text(m_name.group(1)) if m_name else ''

        m_pic = re.search(r'<DIV[^>]*class=["\']?img["\']?[^>]*>.*?<IMG[^>]*src=["\']?([^"\'>\s]+)["\']?', html, re.S | re.I)
        pic = self._fix_pic(m_pic.group(1) if m_pic else '')

        def _field(label):
            m = re.search(rf'<LI>\s*{label}：(.*?)</LI>', html, re.S | re.I)
            return self._clean_text(m.group(1)) if m else ''

        remarks = _field('状　　态')
        actor = _field('主　　演')
        type_name = _field('类　　型')
        area = _field('拍摄地区')

        m_cont = re.search(r'<DIV[^>]*class=["\']?cont["\']?[^>]*>(.*?)</DIV>', html, re.S | re.I)
        content = self._clean_text(m_cont.group(1)) if m_cont else ''

        play_items = []
        m_listt = re.search(r'<DIV[^>]*class=["\']?listt["\']?[^>]*>(.*?)</DIV>', html, re.S | re.I)
        if m_listt:
            ep_matches = re.findall(
                r"<a[^>]*href=['\"]javascript:senfe\([^,]+,[^,]+,(\d+),(\d+),[^)]*\)['\"][^>]*>(.*?)</a>",
                m_listt.group(1), re.S | re.I
            )
            for cid, mno, title in ep_matches:
                ep_name = self._clean_text(title) or f"第{mno}集"
                play_items.append(f"{ep_name}${cid},{mno}")

        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'type_name': type_name,
            'vod_area': area,
            'vod_remarks': remarks,
            'vod_actor': actor,
            'vod_content': content,
            'vod_play_from': '新闪雷MP4',
            'vod_play_url': '#'.join(play_items),
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        encoded_key = quote(key or '', encoding='gb2312', errors='ignore')
        url = f"{self.host}/jdl/List.asp?ClassId=30&type=&searchword={encoded_key}&page={page}"
        html = self._get_html(url)
        return {'list': self._parse_list(html)}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id).split(',')
        if len(parts) >= 2:
            cid, mno = parts[0], parts[1]
        else:
            cid, mno = id, '1'
        play_url = (
            f"{self.host}/PlayMov.asp?ClassId={cid}&video=2&exe=0&down=0"
            f"&movNo={mno}&vgver=undefined&ClientIP={self.ip}"
        )
        html = self._get_html(play_url)
        m = re.search(r"videoarr\.push\('(.*?)'", html)
        if not m:
            return {'parse': 0, 'url': ''}
        video_url = re.sub(r'https?://(?:[\d.]+|[\w\-]+)(?::\d+)?/', f"{self.host}/", m.group(1))
        return {
            'parse': 0,
            'url': video_url,
            'header': {'User-Agent': self.headers['User-Agent']},
        }
