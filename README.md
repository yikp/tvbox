# TVBox jsm.json 点播精简版

基于 [qist/tvbox](https://github.com/qist/tvbox) 精简与修复，专用于新版 **FongMi/TV** 客户端（纯点播，无直播）：

- 移除 `lives` 直播配置及 `tvboxtv.txt`。
- 保留 `jsm.json` 及运行所需的 `jar/spider.jar`、`py/*.py`、`json/*.json`。
- 已将原 `drpy2` 源中的「搜索 • 豆瓣」与「新闪雷 • MP4」移植为标准 Python 爬虫（`py/豆瓣.py`、`py/新闪雷.py`），兼容新版 FongMi/TV。
- 共包含 138 个有效点播站点（111 个 JAR 源 + 12 个 Python 源 + 15 个采集源）。

## 订阅地址

```
https://raw.githubusercontent.com/yikp/tvbox/master/jsm.json
```
