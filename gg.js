const meta = {
  id: "gg",
  name: "黄果短剧",
  version: "1.0.0",
  description: "黄果短剧（huangguoai.com）原生源，对齐首页分类，支持翻页、搜索、详情、播放与封面 AES 解密",
  features: ["search", "cover"]
};

const DEFAULT_HOSTS = ["https://huangguoai.com"];
const NAV_URLS = ["https://huangguoai.com/go-home/", "https://hgai50.com/"];
const UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36";
const IMG_KEY = "f5d965df75336270";
const IMG_IV = "97b60394abc2fbe1";

let cachedHost = "";
let cachedAt = 0;
const HOST_TTL_MS = 30 * 60 * 1000;

function decodeEntities(str) {
  return String(str || "")
    .replace(/&#x([0-9a-f]+);/gi, function (m, hex) {
      var code = parseInt(hex, 16);
      return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : m;
    })
    .replace(/&#(\d+);/g, function (m, dec) {
      var code = parseInt(dec, 10);
      return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : m;
    })
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/g, "'");
}

function cleanText(str) {
  return decodeEntities(String(str || "").replace(/<[^>]*>/g, " "))
    .replace(/\s+/g, " ")
    .trim();
}

function escapeRegExp(str) {
  return String(str || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

async function safeFetchText(url, referer, timeoutMs) {
  var opts = {
    method: "GET",
    headers: { "User-Agent": UA },
    timeoutMs: timeoutMs || 10000
  };
  if (referer) {
    opts.headers.Referer = referer;
  }
  var resp = await fetch(url, opts);
  var body = await resp.text();
  return { status: resp.status, ok: resp.ok, body: body || "" };
}

async function getHost(forceRefresh) {
  var now = Date.now();
  if (!forceRefresh && cachedHost && now - cachedAt < HOST_TTL_MS) {
    return cachedHost;
  }

  var candidates = DEFAULT_HOSTS.slice();
  var seen = {};
  for (var i = 0; i < candidates.length; i++) {
    seen[candidates[i]] = true;
  }

  for (var c = 0; c < candidates.length; c++) {
    if (globalThis.__hongguoCancelled) break;
    var cand = candidates[c];
    try {
      var r = await safeFetchText(cand + "/original/", cand + "/", 8000);
      if (r.ok && r.body.indexOf("hg-drama-card") !== -1) {
        cachedHost = cand;
        cachedAt = Date.now();
        return cand;
      }
    } catch (e) {}
  }

  for (var n = 0; n < NAV_URLS.length; n++) {
    if (globalThis.__hongguoCancelled) break;
    try {
      var navResp = await safeFetchText(NAV_URLS[n], NAV_URLS[n], 8000);
      var urls = navResp.body.match(/https?:\/\/[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || [];
      for (var u = 0; u < urls.length; u++) {
        if (globalThis.__hongguoCancelled) break;
        var hostUrl = urls[u].replace(/^http:/i, "https:").replace(/\/+$/, "");
        if (seen[hostUrl]) continue;
        seen[hostUrl] = true;
        try {
          var check = await safeFetchText(hostUrl + "/original/", hostUrl + "/", 8000);
          if (check.ok && check.body.indexOf("hg-drama-card") !== -1) {
            cachedHost = hostUrl;
            cachedAt = Date.now();
            return hostUrl;
          }
        } catch (e) {}
      }
    } catch (e) {}
  }

  return DEFAULT_HOSTS[0];
}

async function fetchHtml(path) {
  var host = await getHost(false);
  try {
    var r = await safeFetchText(host + path, host + "/", 11000);
    if (
      r.ok &&
      (r.body.indexOf("hg-drama-card") !== -1 ||
        r.body.indexOf("hg-rank-item") !== -1 ||
        r.body.indexOf("videoInitialData") !== -1)
    ) {
      return { html: r.body, host: host };
    }
  } catch (e) {}

  host = await getHost(true);
  try {
    var r2 = await safeFetchText(host + path, host + "/", 11000);
    if (r2.ok) {
      return { html: r2.body, host: host };
    }
  } catch (e) {}
  return { html: "", host: host };
}

function mainSection(html) {
  var idx = html.indexOf("<main");
  var body = idx > 0 ? html.slice(idx) : html;
  var endMain = body.indexOf("</main>");
  if (endMain > 0) {
    body = body.slice(0, endMain);
  }
  var activeRe = /<div\s+class="[^"]*hg-card-grid[^"]*is-active[^"]*"[^>]*>/;
  var mActive = activeRe.exec(body);
  if (mActive) {
    var start = mActive.index;
    var after = start + mActive[0].length;
    var rest = body.slice(after);
    var nextRe = /<div\s+class="[^"]*hg-card-grid[^"]*"[^>]*>/;
    var mNext = nextRe.exec(rest);
    var end = mNext ? after + mNext.index : body.length;
    return body.slice(start, end);
  }
  return body;
}

function extractPic(seg, host) {
  var mPic = /data-src="([^"]+)"/.exec(seg) || /<img[^>]+src="([^"]+)"/.exec(seg);
  if (!mPic) return "";
  var rawPic = decodeEntities(mPic[1]).trim();
  if (!rawPic || rawPic.indexOf("cover-placeholder") !== -1 || rawPic.indexOf("esc(") !== -1) {
    return "";
  }
  return /^https?:\/\//i.test(rawPic) ? rawPic : host + rawPic;
}

function parseCards(html, host) {
  var body = mainSection(html);
  var segments = [];
  if (body.indexOf("hg-drama-card") !== -1) {
    segments = body.split(/<div\s+class="hg-drama-card"[^>]*>/);
  } else if (body.indexOf("hg-rank-item") !== -1) {
    segments = body.split(/<div\s+[^>]*class="[^"]*hg-rank-item[^"]*"[^>]*>/);
  }

  var list = [];
  var seen = {};
  for (var i = 1; i < segments.length; i++) {
    var seg = segments[i];
    var mId = /href="\/(?:video|detail)\/(\d+)\/"/.exec(seg);
    if (!mId) continue;
    var vid = String(mId[1]);
    if (seen[vid]) continue;

    var mTitle =
      /<img[^>]+alt="([^"]+)"/.exec(seg) ||
      /class="hg-drama-card__title"[^>]*>[\s\S]*?<a[^>]*>([\s\S]*?)<\/a>/.exec(seg) ||
      /class="hg-rank-item__title"[^>]*>([\s\S]*?)<\/a>/.exec(seg);
    var title = mTitle ? cleanText(mTitle[1]) : "";
    if (!title) continue;

    var pic = extractPic(seg, host);

    var remarks = "";
    var mEp = /class="hg-drama-card__episode"[^>]*>([\s\S]*?)<\/span>/.exec(seg);
    if (mEp) {
      remarks = cleanText(mEp[1]);
    } else {
      var mRank = /class="hg-rank-num[^"]*"[^>]*>([\s\S]*?)<\/span>/.exec(seg);
      if (mRank) {
        remarks = "TOP " + cleanText(mRank[1]);
      }
    }

    var mDesc = /class="hg-drama-card__desc"[^>]*>([\s\S]*?)<\/p>/.exec(seg);
    var desc = mDesc ? cleanText(mDesc[1]) : "";

    var epNum = 0;
    var mEpNum = /(\d+)\s*集/.exec(remarks);
    if (mEpNum) epNum = parseInt(mEpNum[1], 10) || 0;

    seen[vid] = true;
    list.push({
      vod_id: vid,
      vod_name: title,
      vod_pic: pic,
      vod_remarks: remarks,
      vod_content: desc,
      vod_episodes: epNum
    });
  }
  return list;
}

async function init(ext) {
  return true;
}

async function home(filter) {
  return {
    class: [
      { type_id: "original", type_name: "黄果原创" },
      { type_id: "ai-duanju", type_name: "AI短剧" },
      { type_id: "ai-manju", type_name: "AI漫剧" },
      { type_id: "recommend", type_name: "热门推荐" },
      { type_id: "newest", type_name: "最近上新" },
      { type_id: "ranks/hot", type_name: "热门榜" },
      { type_id: "ranks/recommend", type_name: "推荐榜" },
      { type_id: "ranks/potential", type_name: "潜力榜" }
    ],
    filters: {}
  };
}

async function category(tid, pg, filter, extend) {
  var page = Math.max(1, parseInt(pg, 10) || 1);
  var cid = String(tid || "").trim();
  if (!cid || cid === "all") {
    cid = "original";
  }

  if (cid.indexOf("ranks/") === 0) {
    if (page > 1) {
      return { page: page, pagecount: 1, hasMore: false, limit: 20, total: 0, list: [] };
    }
    var rRes = await fetchHtml("/" + cid + "/");
    var rList = rRes.html ? parseCards(rRes.html, rRes.host) : [];
    return {
      page: 1,
      pagecount: 1,
      hasMore: false,
      limit: rList.length || 20,
      total: rList.length,
      list: rList
    };
  }

  var path = page <= 1 ? "/" + cid + "/" : "/" + cid + "/" + page + "/";
  var res = await fetchHtml(path);
  var list = res.html ? parseCards(res.html, res.host) : [];
  var hasMore = Boolean(res.html && /<link\s+rel="next"\s+href="[^"]+"/.test(res.html));
  return {
    page: page,
    pagecount: hasMore ? page + 1 : page,
    hasMore: hasMore,
    limit: list.length || 30,
    total: hasMore ? (page + 1) * (list.length || 30) : list.length,
    list: list
  };
}

async function search(wd, quick, pg) {
  var keyword = String(wd || "").trim();
  var page = Math.max(1, parseInt(pg, 10) || 1);
  if (!keyword) {
    return { page: page, pagecount: page, hasMore: false, limit: 20, total: 0, list: [] };
  }
  var q = encodeURIComponent(keyword);
  var path = page <= 1 ? "/search/?keyword=" + q : "/search/?keyword=" + q + "&page=" + page;
  var res = await fetchHtml(path);
  var list = res.html ? parseCards(res.html, res.host) : [];
  var hasMore = Boolean(
    res.html &&
      (/<link\s+rel="next"\s+href="[^"]+"/.test(res.html) ||
        res.html.indexOf("page=" + (page + 1)) !== -1)
  );
  return {
    page: page,
    pagecount: hasMore ? page + 1 : page,
    hasMore: hasMore,
    limit: list.length || 20,
    total: list.length,
    list: list
  };
}

async function detail(id) {
  var vid = String(id || "").trim();
  if (!vid) return { list: [] };

  var res = await fetchHtml("/video/" + vid + "/");
  if (!res.html) return { list: [] };

  var title = vid;
  var pic = "";
  var desc = "";
  var author = "";
  var tags = [];
  var epMap = {};

  var mData = /<script[^>]*id="videoInitialData"[^>]*>([\s\S]*?)<\/script>/.exec(res.html);
  if (mData) {
    try {
      var data = JSON.parse(mData[1]);
      if (data.title) title = String(data.title);
      pic = String(data.coverSrc || data.posterSrc || "");
      if (data.description) desc = String(data.description);
      if (data.author) author = String(data.author);
      if (Array.isArray(data.tags)) tags = data.tags;
      if (data.trackingEpisodes && typeof data.trackingEpisodes === "object") {
        var keys = Object.keys(data.trackingEpisodes);
        for (var k = 0; k < keys.length; k++) {
          var n = parseInt(keys[k], 10);
          if (n > 0 && n <= 9999) epMap[n] = true;
        }
      }
    } catch (e) {}
  }

  var epAttrRe = /data-ep-id="(\d+)"/g;
  var mAttr;
  while ((mAttr = epAttrRe.exec(res.html)) !== null) {
    var attrNum = parseInt(mAttr[1], 10);
    if (attrNum > 0 && attrNum <= 9999) epMap[attrNum] = true;
  }

  var epRe = new RegExp("/video/" + escapeRegExp(vid) + "/ep-(\\d+)/", "g");
  var mEp;
  while ((mEp = epRe.exec(res.html)) !== null) {
    var num = parseInt(mEp[1], 10);
    if (num > 0 && num <= 9999) epMap[num] = true;
  }

  var epNums = Object.keys(epMap)
    .map(function (v) {
      return parseInt(v, 10);
    })
    .sort(function (a, b) {
      return a - b;
    });

  if (epNums.length === 0) {
    epNums = [1];
  }

  var episodes = [];
  for (var i = 0; i < epNums.length; i++) {
    var ep = epNums[i];
    episodes.push("第" + ep + "集$" + vid + "_" + ep);
  }

  return {
    list: [
      {
        vod_id: vid,
        vod_name: title,
        vod_pic: pic && !/^https?:\/\//i.test(pic) ? res.host + pic : pic,
        vod_content: desc,
        vod_actor: author,
        vod_tag: tags.join(","),
        vod_episodes: epNums.length,
        vod_play_from: "黄果短剧",
        vod_play_url: episodes.join("#")
      }
    ]
  };
}

async function play(flag, id, flags) {
  var target = String(id || "").trim();
  if (!target) return { parse: 0, url: "", header: {} };

  var vid = target;
  var ep = "1";
  var sepIdx = target.indexOf("_");
  if (sepIdx > 0) {
    vid = target.slice(0, sepIdx);
    ep = target.slice(sepIdx + 1) || "1";
  } else {
    var slashIdx = target.indexOf("/");
    if (slashIdx > 0) {
      vid = target.slice(0, slashIdx);
      ep = target.slice(slashIdx + 1) || "1";
    }
  }

  var host = await getHost(false);
  var ref = host + "/video/" + encodeURIComponent(vid) + "/ep-" + ep + "/";
  var apiUrl = host + "/api/videos/" + encodeURIComponent(vid) + "/episodes/" + encodeURIComponent(ep) + "/playback";

  var resp;
  try {
    resp = await fetch(apiUrl, {
      method: "POST",
      headers: {
        "User-Agent": UA,
        Referer: ref,
        Origin: host,
        "Content-Type": "application/json"
      },
      body: "{}",
      timeoutMs: 11000
    });
  } catch (e) {
    return { parse: 0, url: "", header: {}, error: e.code || "HTTP_0" };
  }

  if (!resp.ok) {
    return { parse: 0, url: "", header: {}, error: "HTTP_" + resp.status };
  }

  var text = await resp.text();
  var payload = null;
  try {
    payload = JSON.parse(text);
  } catch (e) {
    return { parse: 0, url: "", header: {}, error: "INVALID_RESPONSE" };
  }

  var data = payload && payload.data ? payload.data : null;
  var videoUrl =
    data && data.streams && data.streams.main
      ? String(data.streams.main)
      : data && data.video_url
      ? String(data.video_url)
      : "";
  if (!videoUrl || !/^https?:\/\//i.test(videoUrl)) {
    return { parse: 0, url: "", header: {}, error: "NO_STREAM_URL" };
  }

  var headers = {
    "User-Agent": UA,
    Referer: host + "/"
  };
  if (data && data.cdn && data.cdn.m3u8Enabled) {
    if (data.cdn.authKey && data.cdn.authValue) {
      headers[String(data.cdn.authKey)] = String(data.cdn.authValue);
    }
    if (data.cdn.app !== undefined && data.cdn.app !== null) {
      headers["x-cdn-app"] = String(data.cdn.app);
    }
  }

  return {
    parse: 0,
    url: videoUrl,
    header: headers,
    decryptionKey: ""
  };
}

async function cover(url) {
  var target = String(url || "").trim();
  if (!target) return null;
  var host = await getHost(false);
  var fullUrl = /^https?:\/\//i.test(target) ? target : host + target;
  var resp = await fetch(fullUrl, {
    method: "GET",
    headers: { "User-Agent": UA, Referer: host + "/" },
    responseType: "blob",
    timeoutMs: 12000
  });
  if (!resp.ok) return null;
  if (resp.blobId) {
    if (typeof cryptoHost !== "undefined" && typeof cryptoHost.decryptAesCbc === "function") {
      return await cryptoHost.decryptAesCbc(resp.blobId, {
        key: IMG_KEY,
        iv: IMG_IV,
        keyEncoding: "utf8",
        ivEncoding: "utf8",
        passthroughPlainImage: true,
        output: "blob"
      });
    }
    return { blobId: resp.blobId };
  }
  return null;
}

var spider = {
  meta: meta,
  init: init,
  home: home,
  category: category,
  detail: detail,
  play: play,
  search: search,
  cover: cover
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = spider;
}
