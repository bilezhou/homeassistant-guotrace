"""Run with Playwright in offline mode. Only synthetic markup is used."""

from pathlib import Path
import runpy
import sys

from playwright.sync_api import sync_playwright


def check(page, reader):
    def evaluate(code, host="details.jd.com", path="/normal/item.action"):
        return page.evaluate("location => " + code,
                             {"hostname":host, "protocol":"https:", "origin":"https://"+host, "pathname":path})

    page.set_content("""
        <a href="https://details.jd.com/normal/item.action?orderid=123456">订单详情</a>
        <a href="https://details.jd.com/normal/item.action?orderid=123456">查看物流</a>
        <a href="https://details.jd.com.invalid/normal/item.action?orderid=234567">订单详情</a>
        <a href="https://details.jd.com/other?orderid=345678">订单详情</a>
        <a hidden href="https://details.jd.com/normal/item.action?orderid=456789">订单详情</a>
        <a href="https://details.jd.com/normal/item.action?orderId=234567&orderid=123456">订单详情</a>
        <div class="order-item">待收货<a href="https://details.jd.com/normal/item.action?orderId=567890">订单详情</a></div>
    """)
    assert evaluate(reader["_HK_LIST"],"order.jd.hk","/center/list.action") == {
        "state":"links","ids":["567890", "123456"],"routes":{
            "567890":"https://details.jd.com/normal/item.action?orderId=567890",
            "123456":"https://details.jd.com/normal/item.action?orderid=123456"}}
    assert evaluate(reader["_HK_LIST"])["state"] == "unavailable"
    page.set_content("""
        <div class="order-item">订单编号：123456 待发货<button>订单详情</button></div>
        <div class="order-card">订单编号：234567
          <a href="https://details.jd.com/normal/item.action?orderid=234567">234567</a>
          <button data-href="https://details.jd.com/normal/item.action?orderid=234567&amp;source=demo">订单详情</button>
        </div>
        <div class="order-card">订单编号：345678
          <a href="https://details.jd.com/normal/item.action?orderid=456789">订单详情</a>
        </div>
        <a aria-hidden="true" href="https://details.jd.com/normal/item.action?orderid=567890">订单详情</a>
        <button disabled data-href="https://details.jd.com/normal/item.action?orderid=678901">订单详情</button>
    """)
    candidates=evaluate(reader["_HK_LIST"],"order.jd.hk","/center/list.action")
    assert candidates["ids"] == ["234567","123456"]
    target=reader["_hk_detail_target"]("234567", candidates["routes"])
    assert target=="https://details.jd.com/normal/item.action?orderid=234567&source=demo"
    page.set_content("订单详情 订单编号：234567")
    detail=reader["_VERIFIED_DETAIL"].replace("__ORDER__","234567")
    assert evaluate(detail)=={"state":"no_waybill"}
    assert evaluate(detail,path="/not-details")=={"state":"detail_redirect"}
    page.evaluate("document.body.append(' 快递单号：DEMO123456')")
    assert evaluate(detail)["row"]["codes"]==["DEMO123456"]
    page.set_content("订单详情 订单编号：234567*** 快递单号：DEMO123456")
    assert evaluate(detail)=={"state":"loading"}
    page.set_content("""
        <div class="order-item">订单编号：123456 等待收货<button>订单详情</button></div>
        <div class="order-card">订单号：234567 <div role="button">订单详情</div></div>
        <div class="order-item">订单号：345678 <button>确认收货</button></div>
        <div class="order-item">订单号：456789 订单号：567890 <button>订单详情</button></div>
        <div class="order-item">订单号：678901 <button hidden>订单详情</button></div>
        <div class="order-item">订单号：789012 <button disabled>订单详情</button></div>
        <div class="order-item">订单号：890123*** <button>订单详情</button></div>
        <div class="order-item">订单号：901234 <a href="https://invalid.example/">订单详情</a></div>
        <div class="orderItem_hash">订单号：912345 复制<div class="orderItem_controls"><span>订单详情</span></div></div>
        <div class="orderItem_hash">订单号：923456 <div style="visibility:hidden">订单详情</div></div>
        <div class="orderItem_hash">订单号：934567 已取消<button>订单详情</button></div>
        <div class="orderItem_hash"><button>订单详情</button></div>
    """)
    assert evaluate(reader["_HK_LIST"],"order.jd.hk","/center/list.action") == {
        "state":"links","ids":["123456","234567","912345"]}
    page.set_content("""
        订单详情 订单编号：123456<br>承运人：申通快递<br>货运单号：DEMO123456
        <ul class="track-list">
        <li><span class="date">2026-01-09</span><span class="time">10:10</span>
            <b class="stress-txt">已签收</b><span class="txt">本人签收</span></li>
        <li><span class="time">9:30</span><b class="stress-txt">派送中</b><span class="txt">【示例市】正在派送</span></li>
        <li><span class="date">2026-01-08</span><span class="time">22:10</span><span class="txt">已揽收</span></li>
        <li><span class="date">2026-02-31</span><span class="time">12:00</span><span class="txt">包裹已到达</span></li>
        <li><span class="time">10:00</span><span class="txt">包裹已到达</span></li>
        <li>2026-01-07 20:21:03 快递已发出</li>
        </ul>
        <ul class="track-list"><li><span class="time">10:00</span><span class="txt">包裹已到达</span></li></ul>
    """)
    verify=reader["_VERIFIED_DETAIL"]
    assert evaluate(verify.replace("__ORDER__", "765432"))["state"] == "loading"
    result=evaluate(verify.replace("__ORDER__", "123456"))["row"]
    assert result["codes"] == ["DEMO123456"] and result["carrier"] == "申通快递"
    assert [r["time"] for r in result["traces"]] == [
        "2026-01-09 10:10", "2026-01-09 09:30", "2026-01-08 22:10", "2026-01-07 20:21:03",
    ]
    assert result["traces"][1]["location"] == "示例市"
    assert evaluate(reader["_DETAILS"])["traces"] == result["traces"]
    page.evaluate("document.body.append('货运单号：DEMO987654')")
    assert evaluate(reader["_DETAILS"])["traces"] == []
    page.evaluate("document.body.append('请完成安全验证')")
    assert evaluate(verify.replace("__ORDER__", "123456")) == {"state":"check"}


if __name__ == "__main__":
    module=runpy.run_path(str(Path(__file__).resolve().parents[1]/"custom_components/guotrace/jd_render.py"))
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ["chromium"]:
            engine = pw.chromium if name=="msedge" else getattr(pw, name)
            browser=engine.launch(**({"channel":"msedge"} if name=="msedge" else {}))
            try:
                check(browser.new_page(offline=True, service_workers="block"), module)
                print(name, "JD offline pages passed")
            finally:
                browser.close()
