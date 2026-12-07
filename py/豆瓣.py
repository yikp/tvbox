# -*- coding: utf-8 -*-
import json
import math
import requests
from urllib.parse import urlencode
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return '豆瓣'

    def init(self, extend=""):
        self.api_host = 'https://frodo.douban.com/rexxar/api/v2'
        self.apikey = '0ac44ae016490db2204ce0a042db2916'
        self.douban_user = '2297669'
        self.count = 30
        self.headers = {
            'Host': 'frodo.douban.com',
            'Connection': 'Keep-Alive',
            'Referer': 'https://servicewechat.com/wx2f9b06c1de1ccfca/84/page-frame.html',
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/53.0.2785.143 Safari/537.36 '
                'MicroMessenger/7.0.9.501 NetType/WIFI MiniProgramEnv/Windows WindowsWechat'
            ),
        }
        self.pic_suffix = (
            '@Referer=https://api.douban.com/'
            '@User-Agent=Mozilla/5.0%20(Windows%20NT%2010.0;%20Win64;%20x64)'
            '%20AppleWebKit/537.36%20(KHTML,%20like%20Gecko)%20Chrome/113.0.0.0%20Safari/537.36'
        )
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _request(self, path, query=None):
        params = dict(query or {})
        params['apikey'] = self.apikey
        url = f"{self.api_host}{path}?{urlencode(params)}"
        try:
            resp = self.session.get(url, timeout=10)
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    def _format_pic(self, pic_obj):
        if isinstance(pic_obj, dict):
            url = pic_obj.get('normal') or pic_obj.get('large') or ''
        elif isinstance(pic_obj, str):
            url = pic_obj
        else:
            url = ''
        return f"{url}{self.pic_suffix}" if url else ''

    def _parse_items(self, items, for_home=False):
        vods = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            item_type = item.get('type', '')
            if item_type not in ('movie', 'tv'):
                continue
            title = item.get('title') or ''
            if title == '未知电影':
                title = '暂不支持展示'
            rating_obj = item.get('rating') or {}
            rating = rating_obj.get('value') if isinstance(rating_obj, dict) else None
            rat_str = str(rating) if rating else '暂无评分'
            honors = [h.get('title', '') for h in (item.get('honor_infos') or []) if isinstance(h, dict)]
            honor_str = '|'.join(h for h in honors if h)
            remarks = f"{rat_str} {honor_str}".strip()
            vod_id = f"msearch:{item_type}" if for_home else f"{item_type}${item.get('id', '')}"
            vods.append({
                'vod_id': vod_id,
                'vod_name': title,
                'vod_pic': self._format_pic(item.get('pic')),
                'vod_remarks': remarks,
            })
        return vods

    def homeContent(self, filter):
        classes = [
            {'type_id': 'interests', 'type_name': '我的豆瓣'},
            {'type_id': 'hot_gaia', 'type_name': '热门电影'},
            {'type_id': 'tv_hot', 'type_name': '热播剧集'},
            {'type_id': 'show_hot', 'type_name': '热播综艺'},
            {'type_id': 'tv_animation', 'type_name': '热门动漫'},
            {'type_id': 'movie', 'type_name': '电影筛选'},
            {'type_id': 'tv', 'type_name': '电视剧筛选'},
            {'type_id': 'rank_list_movie', 'type_name': '电影榜单'},
            {'type_id': 'rank_list_tv', 'type_name': '电视剧榜单'},
        ]
        filters = {
            'interests': [
                {'key': 'status', 'name': '状态', 'value': [
                    {'n': '想看', 'v': 'mark'}, {'n': '在看', 'v': 'doing'}, {'n': '看过', 'v': 'done'}
                ]},
                {'key': 'subtype_tag', 'name': '形式', 'value': [
                    {'n': '全部', 'v': ''}, {'n': '电影', 'v': 'movie'}, {'n': '电视', 'v': 'tv'}
                ]},
                {'key': 'year_tag', 'name': '年代', 'value': [
                    {'n': '全部', 'v': '全部'}, {'n': '2026', 'v': '2026'}, {'n': '2025', 'v': '2025'},
                    {'n': '2024', 'v': '2024'}, {'n': '2023', 'v': '2023'}, {'n': '2022', 'v': '2022'},
                    {'n': '2021', 'v': '2021'}, {'n': '2020', 'v': '2020'}, {'n': '2019', 'v': '2019'},
                    {'n': '2010年代', 'v': '2010年代'}, {'n': '2000年代', 'v': '2000年代'},
                    {'n': '90年代', 'v': '90年代'}, {'n': '80年代', 'v': '80年代'},
                    {'n': '70年代', 'v': '70年代'}, {'n': '60年代', 'v': '60年代'}, {'n': '更早', 'v': '更早'}
                ]},
            ],
            'hot_gaia': [
                {'key': 'sort', 'name': '排序', 'value': [
                    {'n': '热度', 'v': 'recommend'}, {'n': '最新', 'v': 'time'}, {'n': '评分', 'v': 'rank'}
                ]},
                {'key': 'area', 'name': '地区', 'value': [
                    {'n': '全部', 'v': '全部'}, {'n': '华语', 'v': '华语'}, {'n': '欧美', 'v': '欧美'},
                    {'n': '韩国', 'v': '韩国'}, {'n': '日本', 'v': '日本'}
                ]},
            ],
            'tv_hot': [
                {'key': 'type', 'name': '分类', 'value': [
                    {'n': '综合', 'v': 'tv_hot'}, {'n': '国产剧', 'v': 'tv_domestic'},
                    {'n': '欧美剧', 'v': 'tv_american'}, {'n': '日剧', 'v': 'tv_japanese'},
                    {'n': '韩剧', 'v': 'tv_korean'}, {'n': '动画', 'v': 'tv_animation'}
                ]},
            ],
            'show_hot': [
                {'key': 'type', 'name': '分类', 'value': [
                    {'n': '综合', 'v': 'show_hot'}, {'n': '国内', 'v': 'show_domestic'},
                    {'n': '国外', 'v': 'show_foreign'}
                ]},
            ],
            'movie': [
                {'key': '类型', 'name': '类型', 'value': [
                    {'n': '全部类型', 'v': ''}, {'n': '喜剧', 'v': '喜剧'}, {'n': '爱情', 'v': '爱情'},
                    {'n': '动作', 'v': '动作'}, {'n': '科幻', 'v': '科幻'}, {'n': '动画', 'v': '动画'},
                    {'n': '悬疑', 'v': '悬疑'}, {'n': '犯罪', 'v': '犯罪'}, {'n': '惊悚', 'v': '惊悚'},
                    {'n': '冒险', 'v': '冒险'}, {'n': '音乐', 'v': '音乐'}, {'n': '历史', 'v': '历史'},
                    {'n': '奇幻', 'v': '奇幻'}, {'n': '恐怖', 'v': '恐怖'}, {'n': '战争', 'v': '战争'},
                    {'n': '传记', 'v': '传记'}, {'n': '歌舞', 'v': '歌舞'}, {'n': '武侠', 'v': '武侠'},
                    {'n': '灾难', 'v': '灾难'}, {'n': '西部', 'v': '西部'}, {'n': '纪录片', 'v': '纪录片'},
                    {'n': '短片', 'v': '短片'}
                ]},
                {'key': '地区', 'name': '地区', 'value': [
                    {'n': '全部地区', 'v': ''}, {'n': '华语', 'v': '华语'}, {'n': '欧美', 'v': '欧美'},
                    {'n': '韩国', 'v': '韩国'}, {'n': '日本', 'v': '日本'}, {'n': '中国大陆', 'v': '中国大陆'},
                    {'n': '美国', 'v': '美国'}, {'n': '中国香港', 'v': '中国香港'}, {'n': '中国台湾', 'v': '中国台湾'},
                    {'n': '英国', 'v': '英国'}, {'n': '法国', 'v': '法国'}, {'n': '德国', 'v': '德国'},
                    {'n': '意大利', 'v': '意大利'}, {'n': '西班牙', 'v': '西班牙'}, {'n': '印度', 'v': '印度'},
                    {'n': '泰国', 'v': '泰国'}, {'n': '俄罗斯', 'v': '俄罗斯'}, {'n': '加拿大', 'v': '加拿大'}
                ]},
                {'key': 'sort', 'name': '排序', 'value': [
                    {'n': '综合排序', 'v': 'T'}, {'n': '近期热度', 'v': 'U'},
                    {'n': '首映时间', 'v': 'R'}, {'n': '高分优先', 'v': 'S'}
                ]},
            ],
            'tv': [
                {'key': '类型', 'name': '类型', 'value': [
                    {'n': '全部类型', 'v': ''}, {'n': '喜剧', 'v': '喜剧'}, {'n': '爱情', 'v': '爱情'},
                    {'n': '悬疑', 'v': '悬疑'}, {'n': '动画', 'v': '动画'}, {'n': '武侠', 'v': '武侠'},
                    {'n': '古装', 'v': '古装'}, {'n': '家庭', 'v': '家庭'}, {'n': '犯罪', 'v': '犯罪'},
                    {'n': '科幻', 'v': '科幻'}, {'n': '恐怖', 'v': '恐怖'}, {'n': '历史', 'v': '历史'},
                    {'n': '战争', 'v': '战争'}, {'n': '动作', 'v': '动作'}, {'n': '冒险', 'v': '冒险'},
                    {'n': '传记', 'v': '传记'}, {'n': '剧情', 'v': '剧情'}, {'n': '奇幻', 'v': '奇幻'},
                    {'n': '惊悚', 'v': '惊悚'}, {'n': '灾难', 'v': '灾难'}, {'n': '歌舞', 'v': '歌舞'},
                    {'n': '音乐', 'v': '音乐'}
                ]},
                {'key': '地区', 'name': '地区', 'value': [
                    {'n': '全部地区', 'v': ''}, {'n': '华语', 'v': '华语'}, {'n': '欧美', 'v': '欧美'},
                    {'n': '国外', 'v': '国外'}, {'n': '韩国', 'v': '韩国'}, {'n': '日本', 'v': '日本'},
                    {'n': '中国大陆', 'v': '中国大陆'}, {'n': '中国香港', 'v': '中国香港'}, {'n': '美国', 'v': '美国'},
                    {'n': '英国', 'v': '英国'}, {'n': '泰国', 'v': '泰国'}, {'n': '中国台湾', 'v': '中国台湾'}
                ]},
                {'key': 'sort', 'name': '排序', 'value': [
                    {'n': '综合排序', 'v': 'T'}, {'n': '近期热度', 'v': 'U'},
                    {'n': '首映时间', 'v': 'R'}, {'n': '高分优先', 'v': 'S'}
                ]},
            ],
            'rank_list_movie': [
                {'key': '榜单', 'name': '榜单', 'value': [
                    {'n': '实时热门电影', 'v': 'movie_real_time_hotest'},
                    {'n': '一周口碑电影榜', 'v': 'movie_weekly_best'},
                    {'n': '豆瓣电影Top250', 'v': 'movie_top250'}
                ]},
            ],
            'rank_list_tv': [
                {'key': '榜单', 'name': '榜单', 'value': [
                    {'n': '实时热门电视', 'v': 'tv_real_time_hotest'},
                    {'n': '华语口碑剧集榜', 'v': 'tv_chinese_best_weekly'},
                    {'n': '全球口碑剧集榜', 'v': 'tv_global_best_weekly'},
                    {'n': '国内口碑综艺榜', 'v': 'show_chinese_best_weekly'},
                    {'n': '国外口碑综艺榜', 'v': 'show_global_best_weekly'}
                ]},
            ],
        }
        return {'class': classes, 'filters': filters}

    def homeVideoContent(self):
        res = self._request('/subject_collection/subject_real_time_hotest/items', {})
        return {'list': self._parse_items(res.get('subject_collection_items'), for_home=True)}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        start = (page - 1) * self.count
        ext = extend or {}
        res = {}
        if tid == 'interests':
            path = f"/user/{self.douban_user}/interests"
            res = self._request(path, {
                'type': 'movie',
                'status': ext.get('status', 'mark'),
                'subtype_tag': ext.get('subtype_tag', ''),
                'year_tag': ext.get('year_tag', '全部'),
                'start': start,
                'count': self.count,
            })
            items = [it.get('subject') for it in (res.get('interests') or []) if isinstance(it, dict) and it.get('subject')]
        elif tid == 'hot_gaia':
            res = self._request('/movie/hot_gaia', {
                'area': ext.get('area', '全部'),
                'sort': ext.get('sort', 'recommend'),
                'start': start,
                'count': self.count,
            })
            items = res.get('items') or []
        elif tid in ('tv_hot', 'show_hot', 'tv_animation'):
            stype = ext.get('type') or tid
            res = self._request(f'/subject_collection/{stype}/items', {'start': start, 'count': self.count})
            items = res.get('subject_collection_items') or []
        elif tid.startswith('rank_list'):
            default_id = 'movie_real_time_hotest' if tid == 'rank_list_movie' else 'tv_real_time_hotest'
            bid = ext.get('榜单') or default_id
            res = self._request(f'/subject_collection/{bid}/items', {'start': start, 'count': self.count})
            items = res.get('subject_collection_items') or []
        else:
            sort = ext.get('sort', 'T')
            tags = ','.join(v for k, v in ext.items() if k != 'sort' and v)
            if tid == 'movie':
                selected = {'类型': ext.get('类型', ''), '地区': ext.get('地区', '')}
            else:
                lx = ext.get('类型', '')
                selected = {'类型': lx, '形式': f"{lx}地区" if lx else '', '地区': ext.get('地区', '')}
            res = self._request(f'/{tid}/recommend', {
                'tags': tags,
                'sort': sort,
                'refresh': 0,
                'selected_categories': json.dumps(selected, ensure_ascii=False),
                'start': start,
                'count': self.count,
            })
            items = res.get('items') or []

        total = int(res.get('total') or 0)
        pagecount = math.ceil(total / self.count) if total > 0 else page
        return {
            'page': page,
            'pagecount': pagecount,
            'limit': self.count,
            'total': total,
            'list': self._parse_items(items, for_home=False),
        }

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        vid = ids[0]
        if '$' in vid:
            item_type, item_id = vid.split('$', 1)
        else:
            item_type, item_id = 'movie', vid
        info = self._request(f'/{item_type}/{item_id}', {})
        if not info:
            return {'list': []}
        directors = ','.join(d.get('name', '') for d in (info.get('directors') or []) if isinstance(d, dict))
        actors = ','.join(a.get('name', '') for a in (info.get('actors') or []) if isinstance(a, dict))
        genres = ','.join(info.get('genres') or [])
        countries = ','.join(info.get('countries') or [])
        rating_obj = info.get('rating') or {}
        rating = rating_obj.get('value') if isinstance(rating_obj, dict) else ''
        vod = {
            'vod_id': vid,
            'vod_name': info.get('title', ''),
            'vod_pic': self._format_pic(info.get('pic')),
            'type_name': genres,
            'vod_year': str(info.get('year', '')),
            'vod_area': countries,
            'vod_remarks': f"豆瓣评分 {rating}" if rating else '',
            'vod_actor': actors,
            'vod_director': directors,
            'vod_content': info.get('intro', ''),
            'vod_play_from': '豆瓣(请使用聚合搜索播放)',
            'vod_play_url': f"点击搜索播放${vid}",
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        res = self._request('/search/weixin', {'q': key, 'start': 0, 'count': 20})
        items = []
        for it in (res.get('items') or []):
            target = it.get('target') if isinstance(it, dict) else None
            target_type = it.get('target_type', '') if isinstance(it, dict) else ''
            if isinstance(target, dict) and target_type in ('movie', 'tv'):
                target['type'] = target_type
                items.append(target)
        return {'list': self._parse_items(items, for_home=False)}

    def playerContent(self, flag, id, vipFlags):
        return {'parse': 0, 'url': ''}
