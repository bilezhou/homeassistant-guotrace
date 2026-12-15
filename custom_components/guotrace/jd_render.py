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
    if (!login && location.hostname !== "order.jd.com") return {state:"unavailable"};
    const text = document.body?.innerText || "";
    if (/请完成安全验证|请先完成验证|请拖动滑块|访问受限/.test(text) ||
        /verify|risk|challenge|captcha|safecheck/i.test(location.pathname)) return {state:"check"};
    if (login) return {state:"login"};
    const cards = Array.from(document.querySelectorAll('[class*="orderCard-"]'));
    if (!cards.length) {
        if (/暂无订单|您还没有订单|没有符合条件的订单|暂无相关订单/.test(text))
            return {state:"empty", rows:[]};
        return {state:"loading"};
    }
    const rows = cards.slice(0,40).map((card,i) => {
        const get = name => (card.querySelector('[class*="'+name+'-"]')?.innerText||"").trim();
        const title = get("productTitle").slice(0,160);
        const pic = card.querySelector('[class*="goodImg-"] img')?.src||"";
        const status = get("statusText").slice(0,32);
        const logistics = get("logisticsBar");
        const hints = ["本人已签收","本人签收","已取件","待取件","待自提","已入柜","已入库","驿站代收","已签收","已送达","已完成","派送中","运输中","待揽收","待发货","已发货","已出库","已揽收","已取消"];
        const ticket = logistics.match(/(?:取件码|取货码)\s*[:：]\s*([A-Za-z0-9-]{3,15})(?![A-Za-z0-9*＊-])/);
        const codes = Array.from(logistics.matchAll(/(?:物流单号|运单号码?|快递单号|运单编号|配送单号)\s*[:：]?\s*([A-Za-z0-9-]{8,48})/g),m=>m[1]);
        return {i, title, image:pic.startsWith("https://")?pic.slice(0,1000):"",
                status, date:get("orderTime").slice(0,30), codes,
                pickupCode:new Set(codes).size===1 && ticket && !/验证码|已失效|已作废/.test(logistics) ? ticket[1] : "",
                event:hints.find(s=>logistics.includes(s)) || ""};
    });
    return {state:"orders", rows};
})()"""

_DETAILS = r"""(() => {
    if(location.hostname!=="details.jd.com")return null;
    const text=document.body?.innerText||"";
    if(/验证身份|请完成安全验证|请拖动滑块/.test(text))return {check:true};
    if(!text.includes("订单跟踪") && !text.includes("订单信息"))return null;
    const codes=Array.from(text.matchAll(/(?:物流单号|运单号码?|快递单号|运单编号|配送单号|货运单号)\s*[:：]?\s*([A-Za-z0-9-]{8,48})/g),m=>m[1]);
    const carrier=["京东物流","京东快递","顺丰速运","顺丰快递","中通快递","圆通速递","申通快递","韵达快递","极兔速递","邮政快递","德邦快递"].find(v=>text.includes(v)) || "";
    const traces=[];
    // Only read individually dated logistics rows. Never assign one order's
    // progress to multiple shipments or include arbitrary page text.
    if (new Set(codes).size === 1) {
        const selectors = ['.track-list li', '#track-list li', '.track-rcol li',
            '[class*="trackList"] li', '[class*="logisticsTrack"] li', '.track-list tr'];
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
            if(location.hostname!=="order.jd.com")return false;
            const el=document.querySelectorAll('[class*="orderCard-"]')[%d]?.querySelector('[class*="detailLink-"]');
            if(!el || el.innerText.trim() !== "订单详情") return false;
            el.click();return true;
        })()""" % index)
        if not opened:
            return {}
        page.session = None
        for _ in range(8):
            time.sleep(.3)
            targets = page.command("Target.getTargets")["targetInfos"]
            tab = next((t["targetId"] for t in targets if t["targetId"] not in existing
                        and t["type"] == "page" and t["url"].startswith("https://details.jd.com/")), None)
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
    for _ in range(25):
        time.sleep(.6)
        view = page.view(_CARDS)
        if not view or view.get("state") == "loading":
            last = None
            continue
        if view.get("state") == "orders" and not all(r.get("status") for r in view["rows"]):
            last = None
            continue
        if view == last:
            break
        last = view
    if not last or last.get("state") not in {"orders", "empty"}:
        return {"state": (last or {}).get("state", "unavailable")}
    rows = last["rows"]
    if not all(row.get("status") for row in rows):
        return {"state": "unavailable"}
    # Bound the work per refresh. Prioritize open orders and follow no other links.
    candidates = [row for row in rows if not row["codes"] and row["status"] not in
                  {"已取消", "交易关闭", "等待付款", "待付款", "待发货"}]
    candidates.sort(key=lambda row: row["status"] in {"已完成", "已收货", "已签收"})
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
            row.update(detail)
    return last


def read_site(page, options):
    page.open_jd(options["cookies"])
    return read_orders(page, options["limit"])
