"""Private one-shot Chromium renderer for the signed-in JD orders site.

The site loads orders after the static HTML. A fresh, sandboxed browser reads
the visible page. There are no browser profiles to import or network listeners.
Only the caller's selected JD session is used. No browser cookies are exported.
"""
import time


# Read the visible order cards only. Do not collect addresses, contacts, order
# IDs, or a serialized copy of the page. Only real waybill labels are accepted.
_CARDS = r"""(() => {
    if (location.href === "about:blank" || document.readyState === "loading") return {state:"loading"};
    const login = ["passport.jd.com", "plogin.m.jd.com"].includes(location.hostname);
    const site = ({"order.jd.com":"desktop","trade.m.jd.com":"mobile"})[location.hostname];
    if (location.protocol !== "https:" || location.port || (!site && !login)) return {state:"unavailable"};
    const text = document.body?.innerText || "";
    if (/操作过于频繁|访问过于频繁|请求过于频繁/.test(text)) return {state:"limited"};
    if (/请完成安全验证|请先完成验证|请拖动滑块|访问受限|账号存在风险|账号异常|安全校验/.test(text) ||
        /verify|risk|challenge|captcha|safecheck/i.test(location.pathname)) return {state:"check"};
    if (login || /请(?:先|重新)?登录后查看订单|登录(?:状态)?已失效/.test(text)) return {state:"login"};
    const selector = '[class*="orderCard-"],.order-item,.order_item,.orderItem,.order-card,.order_box,.order-tb tbody[id^="tb-"]';
    const cards = Array.from(document.querySelectorAll(selector)).filter(c=>!c.querySelector(selector) && c.getClientRects().length);
    if (!cards.length) {
        const empty = document.querySelector('[class*="emptyStateWrapper"],.order-empty,.order_empty');
        const message = (empty?.innerText || text).replace(/\s+/g,"");
        if (/登录后查看|请先登录|登录后即可/.test(message)) return {state:"login"};
        if (/加载失败|重新加载|网络异常|系统繁忙|稍后重试/.test(message)) return {state:"incomplete"};
        const noOrders = /(?:暂无|没有|尚无|未找到|没找到|未查到|没有找到|没有查到|没有查询到|暂时无)(?:任何|相关的?|符合(?:筛选|搜索|查询)?条件的?|满足条件的?|此类|可显示的?)?订单/;
        const emptyCart = /还没(?:有)?(?:买过|购买|下过单|下单)|订单(?:列表)?(?:还是|是)?空空(?:如也|的)|订单列表为空/;
        const signedOut = /请登录|登录后再|点击登录|重新登录/.test(message);
        if (!signedOut && (noOrders.test(message) || (empty && emptyCart.test(message))))
            return {state:"empty", site, rows:[]};
        return {state:"loading", incomplete:Boolean(empty && empty.getClientRects().length)};
    }
    const rows = cards.slice(0,40).map((card,i) => {
        const get = (name,more) => (card.querySelector('[class*="'+name+'-"],'+more)?.innerText||"").trim();
        const title = get("productTitle",".goods-name,.goods_name,.p-name,.sku-name,.product-name,.item-name").slice(0,160);
        const pic = card.querySelector('[class*="goodImg-"] img,.goods-img img,.p-img img,.goods_img img,.sku-img img')?.src||"";
        const status = get("statusText",".order-status,.order_status,.orderStatus,.status,.state .ftx-02,.state .ftx-03").slice(0,32);
        const logistics = Array.from(card.querySelectorAll('[class*="logisticsBar-"],.logistics,.logistics-info,.track-info,.express-info,.order-track,.logistics_info'))
           .map(el=>el.innerText||"").join("\n");
        const hints = ["本人已签收","本人签收","已取件","待取件","待自提","已入柜","已入库","驿站代收","已签收","已送达","已完成","派送中","运输中","待揽收","待发货","已发货","已出库","已揽收","已取消"];
        const ticket = logistics.match(/(?:取件码|取货码)\s*[:：]\s*([A-Za-z0-9-]{3,15})(?![A-Za-z0-9*＊-])/);
        const codes = [...new Set(Array.from(logistics.matchAll(/(?:物流单号|运单号码?|快递单号|运单编号|配送单号|货运单号)\s*[:：]?\s*([A-Za-z0-9-]{8,48})(?![A-Za-z0-9*＊-])/g),m=>m[1]))];
        const carrier = ["京东物流","京东快递","顺丰速运","顺丰快递","中通快递","圆通速递","申通快递","韵达快递","极兔速递","邮政快递","德邦快递"].find(v=>logistics.includes(v))||"";
        const eta = logistics.match(/预计(?:于|在)?\s*(?:今天|今日|明天|明日|后天|\d{1,2}月\d{1,2}日)\s*(?:(?:上午|下午|晚上)?\s*\d{1,2}(?::\d{2}|点|时)前?)?\s*(?:送达|到达|送到)/);
        return {i, title, image:pic.startsWith("https://")?pic.slice(0,1000):"",
                estimatedDeliveryDesc: codes.length===1 && eta ? eta[0] : "",
                status, date:get("orderTime",".order-time,.order_time,.dealtime").slice(0,30), codes,
                carrier:codes.length===1?carrier:"",
                pickupCode:new Set(codes).size===1 && ticket && !/验证码|已失效|已作废/.test(logistics) ? ticket[1] : "",
                event:codes.length===1 ? hints.find(s=>logistics.includes(s)) || "" : ""};
    });
    return {state:"orders", site, rows};
})()"""

_DETAILS = r"""(() => {
    if(location.protocol!=="https:" || location.port ||
       !["details.jd.com","trade.m.jd.com"].includes(location.hostname))return null;
    const text=document.body?.innerText||"";
    if(/验证身份|请完成安全验证|请拖动滑块/.test(text))return {check:true};
    if(!/订单跟踪|订单信息|物流详情|物流信息|订单详情/.test(text))return null;
    const codes=Array.from(text.matchAll(/(?:物流单号|运单号码?|快递单号|运单编号|配送单号|货运单号)\s*[:：]?\s*([A-Za-z0-9-]{8,48})(?![A-Za-z0-9*＊-])/g),m=>m[1]);
    const carrier=["京东物流","京东快递","顺丰速运","顺丰快递","中通快递","圆通速递","申通快递","韵达快递","极兔速递","邮政快递","德邦快递"].find(v=>text.includes(v)) || "";
    const traces=[];
    // Only read individually dated logistics rows. Never assign one order's
    // progress to multiple shipments or include arbitrary page text.
    if (new Set(codes).size === 1) {
        const selectors = ['.track-list li', '#track-list li', '.track-rcol li',
            '[class*="trackList"] li', '[class*="logisticsTrack"] li', '.track-list tr', '.logistics-list li', '.track-item'];
        for (const el of document.querySelectorAll(selectors.join(","))) {
            const row=(el.innerText||"").replace(/\s+/g," ").trim();
            const match=row.match(/^(\d{4}[-/]\d{1,2}[-/]\d{1,2})\s*(?:星期[一二三四五六日]\s*)?(\d{1,2}:\d{2}(?::\d{2})?)\s+(.{2,500})$/);
            if (!match || !/快递|配送|签收|包裹|揽收|派送|取件|分拣|运送|到达|发出|出库/.test(match[3])) continue;
            traces.push({time:match[1]+" "+match[2], text:match[3]});
            if (traces.length >= 100) break;
        }
    }
    return {codes:[...new Set(codes)],carrier,traces};
})()"""


def _details(page, index):
    """Open only the site's read-only order detail link for this card."""
    primary = page.session
    tab = None
    try:
        page.session = None
        existing = {t["targetId"] for t in page.command("Target.getTargets")["targetInfos"]}
        page.session = primary
        opened = page.view("""(() => {
            if(location.protocol!=="https:" || location.port ||
               !["order.jd.com","trade.m.jd.com"].includes(location.hostname))return false;
            const selector = '[class*="orderCard-"],.order-item,.order_item,.orderItem,.order-card,.order_box,.order-tb tbody[id^="tb-"]';
            const card=Array.from(document.querySelectorAll(selector)).filter(c=>!c.querySelector(selector) && c.getClientRects().length)[%d];
            if(!card)return false;
            const links=Array.from(card.querySelectorAll('a[href]')).filter(el=>/^(订单详情|查看物流|物流详情)$/.test(el.innerText.trim()));
            for (const el of links){
                const u=new URL(el.href);
                if (u.protocol!=="https:" || u.username || u.password || u.port) continue;
                const expected={"order.jd.com":"details.jd.com","trade.m.jd.com":"trade.m.jd.com"};
                if(u.hostname!==expected[location.hostname] || !/orderdetail|orderdetails|ordertrack|logistic|order_tracking|order_detail/i.test(u.pathname))continue;
                window.open(u.href,"_blank","noopener");return true;
            }
            const el=card.querySelector('[class*="detailLink-"]');
            if(!el || el.innerText.trim()!=="订单详情" || el.href)return false;
            el.click();return true;
        })()""" % index)
        if not opened:
            return {}
        page.session = None
        for _ in range(8):
            time.sleep(.3)
            targets = page.command("Target.getTargets")["targetInfos"]
            tab = next((t["targetId"] for t in targets if t["targetId"] not in existing
                        and t["type"] == "page" and t["url"].startswith((
                            "https://details.jd.com/", "https://trade.m.jd.com/order/",
                        ))), None)
            if tab:
                break
        if not tab:
            return {}
        page.session = page.command("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
        for _ in range(7):
            time.sleep(.5)
            result = page.view(_DETAILS)
            if result:
                return result
        return {}
    finally:
        page.session = None
        if tab:
            page.command("Target.closeTarget", targetId=tab)
        page.session = primary


def read_orders(page, limit):
    last = None
    incomplete = False
    for attempt in range(25):
        time.sleep(.6)
        view = page.view(_CARDS)
        if not view or view.get("state") == "loading":
            incomplete = bool((view or {}).get("incomplete"))
            last = None
            continue
        if view.get("state") == "orders" and not all(r.get("status") for r in view["rows"]):
            last = None
            continue
        if view == last:
            # The empty placeholder can precede the asynchronous card list.
            if view.get("state") != "empty" or attempt >= 5:
                break
        last = view
    if not last or last.get("state") not in {"orders", "empty"}:
        return {"state": (last or {}).get("state", "incomplete" if incomplete else "unavailable")}
    rows = last["rows"]
    if not all(row.get("status") for row in rows):
        return {"state": "unavailable"}
    # Bound the work per refresh. Prioritize open orders and follow no other links.
    completed = {"已完成", "已收货", "已签收", "交易成功", "已评价"}
    candidates = [row for row in rows if len(row["codes"]) <= 1 and row["status"] not in
                  {"已取消", "交易关闭", "等待付款", "待付款", "待发货", "等待发货", "待出库"}
                  and not (row["codes"] and row["status"] in completed)]
    candidates.sort(key=lambda row: (row["status"] in completed, bool(row["codes"])))
    for row in candidates[:min(limit, 5)]:
        if page.deadline - time.monotonic() < 8:
            break
        try:
            detail = _details(page, row["i"])
        except (RuntimeError, TimeoutError, KeyError):
            break
        if detail.get("check"):
            last["details_blocked"] = True
            break
        if detail.get("codes"):
            if row["codes"] and set(row["codes"]) != set(detail["codes"]):
                continue
            if len(detail["codes"]) > 1:
                detail.update(carrier="", traces=[])
            row.update({k: v for k, v in detail.items() if v})
    return last


def read_site(page, options):
    page.open_jd(options["cookies"], options.get("site", "desktop"))
    return read_orders(page, options["limit"])
