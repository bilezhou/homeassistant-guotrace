// Run from the project root with node tests/test_card_accounts.cjs.
const assert = require("node:assert/strict");
global.window={};
global.HTMLElement=class {attachShadow(){this.shadowRoot={innerHTML:""};} getBoundingClientRect(){return {width:360}}}
global.customElements={get(){},define(tag,cls){global.Card=cls}};
require("../custom_components/guotrace/frontend/guotrace-card.js");
const card=new Card();
for(const method of ["_applyVisualConfig","_applyResponsiveSize","_bindEvents","_scheduleLoad"])card[method]=()=>{};
card.setConfig({});
card._loaded=true;
card._payload={accounts:[{entry_id:"c",account_name:"Cainiao",platform:"cainiao"},{entry_id:"d",account_name:"Second",platform:"taobao"},{entry_id:"j",account_name:"JD",platform:"jd",partial:true,warning:"no readable data",counts:{total:0}}],packages:[{entry_id:"c",source:"cainiao",account_name:"Cainiao",linked_accounts:[{entry_id:"c"},{entry_id:"d"}],canonical_status:"in_transit",title:"sample"}]};
card._activeAccount="d";
// A link to another account is not a substitute for that account's own record.
assert.equal(card._accountFilteredPackages().length,0);
card._render();
assert.ok(!card.shadowRoot.innerHTML.includes("no readable data"));
card._activeAccount="j";
card._render();
assert.ok(card.shadowRoot.innerHTML.includes("no readable data"));
assert.ok(card.shadowRoot.innerHTML.includes("<b>—</b>"));
console.log("CARD_FILTER_AND_WARNING_OK");
const jd = card._payload.accounts[2];
jd.partial = false;
jd.warning = "";
jd.untracked_orders = [{title:"test <script>", status:"已完成",date:"2026-12-10"}];
card._render();
assert.ok(card.shadowRoot.innerHTML.includes("1 笔订单未提供运单号"));
assert.ok(card.shadowRoot.innerHTML.includes("test &lt;script&gt;"));
assert.equal(card._statusCounts().all,0);
card._activeAccount="c";
card._render();
assert.ok(!card.shadowRoot.innerHTML.includes("1 笔订单未提供运单号"));
console.log("CARD_ORDER_SEPARATION_OK");

window.location = {origin:"http://home.example"};
const parcel = {canonical_status:"delivered", title:"item"};
const url = "https://img.alicdn.com/bao/uploaded/i3/123/example.jpg";
const withImage = card._renderParcel({...parcel, image_url:url});
assert.ok(withImage.includes('class="parcel-image"'));
assert.ok(withImage.includes('<img src="' + url + '"'));
assert.ok(!withImage.includes("📦"));
assert.ok(!card._renderParcel({...parcel, canonical_status:"in_transit", image_url:url}).includes("📦"));
const noImage = card._renderParcel(parcel);
assert.ok(noImage.includes("📦") && !noImage.includes("<img "));
assert.ok(card._renderParcel({...parcel, image_url:"javascript:void(0)"}).includes("📦"));
card.setConfig({show_images:false});
assert.ok(!card._renderParcel({...parcel, image_url:url}).includes("parcel-image"));
assert.ok(!card._renderParcel(parcel).includes("📦"));
card.setConfig({show_images:true});

function mockImage(complete, naturalWidth) {
  return {
    complete, naturalWidth, replacedBy:null,
    replaceWith(text) { this.replacedBy = text; },
    addEventListener(name, handler) { this[name] = handler; },
  };
}
const loaded = mockImage(true, 200);
const broken = mockImage(true, 0);
const pending = mockImage(false, 0);
card.shadowRoot.querySelector = () => null;
card.shadowRoot.querySelectorAll = sel => sel === ".parcel-image img" ? [loaded, broken, pending] : [];
Card.prototype._bindEvents.call(card);
assert.equal(loaded.replacedBy, null);
assert.equal(broken.replacedBy, "📦");
assert.equal(pending.replacedBy, null);
pending.error();
assert.equal(pending.replacedBy, "📦");
console.log("CARD_IMAGE_FALLBACK_OK");

const signed = {
  canonical_status:"delivered", latest_event:"SIGN", carrier:"顺丰速运",
  signed_time:"2026-11-22T19:27:36+08:00", latest_time:"2026-11-23T10:10:00+08:00",
  last_seen_at:"2026-12-12T12:00:00+08:00", timeline:[{text:"SIGN"}]
};
const signedHTML = card._renderParcel(signed);
assert.ok(signedHTML.includes("顺丰速运"));
assert.ok(signedHTML.includes("已签收") && !signedHTML.includes("SIGN"));
const collectedHTML = card._renderParcel({...signed,canonical_status:"picked_up",pickup_code:"OLD_CODE",pickup_station:"示例驿站"});
assert.ok(collectedHTML.includes("已取件") && !collectedHTML.includes("OLD_CODE"));
assert.ok(collectedHTML.includes('datetime="2026-11-23T02:10:00.000Z"'));
assert.ok(signedHTML.includes('datetime="2026-11-22T11:27:36.000Z"'));
assert.ok(signedHTML.includes('title="签收时间 '));
const undated = card._renderParcel({canonical_status:"delivered", last_seen_at:signed.last_seen_at});
assert.ok(!undated.includes("<time") && !undated.includes("未知承运商"));
assert.ok(!card._renderParcel({canonical_status:"delivered", signed_time:"99999999999999999"}).includes("<time"));
const newer = {...signed, signed_time:"2026-11-23T10:00:00+08:00", latest_time:""};
assert.ok(card._compareParcels(newer,signed) < 0);
console.log("CARD_SIGNATURE_AND_CARRIER_OK");

const freshCard = () => {
  const view = new Card();
  for (const method of ["_applyVisualConfig", "_applyResponsiveSize", "_bindEvents", "_scheduleLoad"])
    view[method] = () => {};
  view._loaded = true;
  return view;
};
const all = freshCard(), recent = freshCard();
const ago = days => new Date(Date.now() - days * 86400000).toISOString();
const records = Array.from({length: 125}, (_, i) => ({
  canonical_status:"delivered", entry_id:"a", signed_time:ago(i + 0.5),
}));
records.push({canonical_status:"picked_up", entry_id:"a", signed_time:ago(1)});
records.push({canonical_status:"in_transit", entry_id:"b", latest_time:ago(60)});
records.push({canonical_status:"delivered", entry_id:"b", last_seen_at:ago(30)});
all._payload = recent._payload = {accounts:[], packages:records};
all.setConfig({});
recent.setConfig({completed_days:7});
assert.equal(all._visiblePackages().length, 128);
assert.equal(recent._visiblePackages().length, 10); // 7 signed, 1 picked up, 1 in transit, 1 undated
assert.equal(all._statusCounts().delivered, 127);
assert.equal(recent._statusCounts().delivered, 9);
assert.ok(!all.shadowRoot.innerHTML.includes("已显示前"));
recent.setConfig({completed_days:0, max_items:0});
assert.equal(recent._visiblePackages().length, 128);
recent.setConfig({completed_days:7, max_items:3});
assert.equal(recent._visiblePackages().length, 3);
assert.ok(recent.shadowRoot.innerHTML.includes("已显示前 3 件"));
recent._activeAccount = "b";
recent._render();
assert.equal(recent._visiblePackages().length, 2);
assert.ok(!recent.shadowRoot.innerHTML.includes("已显示前"));
assert.equal(all._visiblePackages().length, 128);
const eventList = [{time:ago(3),text:"OLDER"}, {time:ago(1),text:"NEWER"}];
const tile = all._renderParcel({...signed,timeline:eventList});
assert.ok(tile.includes('class="timeline-open"') && !tile.includes("OLDER"));
assert.ok(!tile.includes('<details class="timeline"'));
const timelineHTML = all._timelineHTML(eventList);
assert.ok(timelineHTML.indexOf("NEWER") < timelineHTML.indexOf("OLDER"));
assert.equal(eventList[0].text,"OLDER");
console.log("CARD_FULL_HISTORY_AND_PER_CARD_DAYS_OK");

const small = freshCard();
small.setConfig({layout:"list", density:"compact", show_account:false, group_by:"none",
  show_untracked_orders:false, show_completed:true, sort_by:"status"});
small._payload = {
  accounts:[{entry_id:"a", platform:"cainiao",name:"SECRET_ONE",updated_at:ago(1)},
            {entry_id:"j",platform:"jd",name:"SECRET_TWO",updated_at:ago(2),
              order_summary:{without_tracking:1}}],
  packages:["delivered","unknown","exception","ready_for_pickup","pending_shipment","in_transit"]
    .map(canonical_status=>({canonical_status,entry_id:"a",account_name:"SECRET_ONE"}))
};
small._render();
assert.equal(small._overview,true);
assert.deepEqual(small._visiblePackages().map(p=>p.canonical_status),
  ["ready_for_pickup","exception","in_transit","pending_shipment","unknown"]);
assert.ok(!small.shadowRoot.innerHTML.includes("SECRET_"));
assert.ok(small.shadowRoot.innerHTML.includes("已完成 1 件 · 展开"));
assert.equal(small._statusCounts().in_transit,1);
small._activeStatus = "delivered";
assert.equal(small._visiblePackages().length,1);
small._activeAccount="j";
small._activeStatus="all";
small._render();
assert.ok(!small.shadowRoot.innerHTML.includes("1 笔无运单号订单"));
assert.equal(small._latestUpdate(),small._payload.accounts[1].updated_at);
assert.ok(!small.shadowRoot.innerHTML.includes("SECRET_"));
console.log("CARD_OVERVIEW_AND_PRIVACY_OK");

(async () => {
  const calls=[];
  small._hass = {callWS: async msg=>{calls.push(msg);return small._payload;}};
  await small._load();
  await small._load(true);
  clearTimeout(small._feedbackTimer);
  assert.deepEqual(calls,[{type:"guotrace/packages",entry_ids:["j"]},
    {type:"guotrace/packages",entry_ids:["j"],refresh:true,refresh_entry_id:"j"}]);
  console.log("CARD_MANUAL_SYNC_OK");
  recent.setConfig({statuses:["delivered"]});
  recent._hass = {callWS: async msg => {
    assert.ok(!msg.statuses);
    return {accounts:[],packages:records};
  }};
  await recent._load();
  assert.equal(recent._error, "");
  assert.equal(recent._visiblePackages().length, 127);
  assert.ok(recent._visiblePackages().some(p => p.canonical_status === "picked_up"));
  console.log("CARD_STATUS_GROUPS_OK");

  // Same waybill, different metadata. Only the aggregate uses a representative.
  const a = {entry_id:"a",platform:"cainiao",account_name:"Alias",updated_at:ago(2)};
  const b = {entry_id:"b",platform:"cainiao",account_name:"Alias",updated_at:ago(1)};
  const first = {...signed, entry_id:"a", tracking_number:"AB-123456", account_name:"Alias",
    linked_accounts:[a],title:"FIRST_TITLE", image_url:url, pickup_code:"FIRST_CODE",
    timeline:[{text:"FIRST_EVENT"}]};
  const second = {entry_id:"b",tracking_number:"ab123456",account_name:"Alias",
    linked_accounts:[b],title:"SECOND_TITLE",canonical_status:"ready_for_pickup",
    carrier:"Express", pickup_code:"SECOND_CODE", timeline:[{text:"SECOND_EVENT"}]};
  const own = {entry_id:"b",tracking_number:"AB123457",title:"ONLY_B",carrier:"Local",canonical_status:"in_transit"};
  const combined = {accounts:[a,b],revision:"a:1|b:1",packages:[{...first,linked_accounts:[a,b]},own]};
  const snapshots = {
    a:{accounts:[a],revision:"a:1",packages:[first]},
    b:{accounts:[b],revision:"b:1",packages:[second,own]},
  };
  const view = freshCard();
  const messages = [];
  view.setConfig({entry_ids:["a","b"]});
  const receive = async msg => {
    messages.push(msg);
    return msg.entry_ids?.length === 1 ? snapshots[msg.entry_ids[0]] : combined;
  };
  view._hass = {callWS:receive};
  await view._load();
  const html = () => view.shadowRoot.innerHTML;
  assert.equal(view._statusCounts().all,2);
  assert.ok(html().includes("2 个账号可见") && html().includes("Alias (2)"));
  view._activeStatus = "delivered";
  view._query = "FIRST";
  view._carrier = "顺丰速运";
  view._feedback = "上一次提示";
  let change, click;
  view.shadowRoot.querySelector = sel => sel === ".account-select select" ?
    {addEventListener:(event,handler) => {change = handler;}} : null;
  view.shadowRoot.querySelectorAll = sel => sel === "[data-visibility]" ?
    [{dataset:{visibility:"only"},addEventListener:(event,handler) => {click = handler;}}] : [];
  Card.prototype._bindEvents.call(view);
  const switching = change({currentTarget:{value:"b"}});
  assert.ok(!html().includes("FIRST_") && !html().includes("上一次提示"));
  await switching;
  assert.deepEqual(messages,[{type:"guotrace/packages",entry_ids:["a","b"]},
    {type:"guotrace/packages",entry_ids:["b"]}]);
  assert.equal(view._latestUpdate(),b.updated_at);
  assert.ok(html().includes('value="a"') && html().includes('value="b" selected'));
  assert.ok(html().includes("SECOND_TITLE") && !html().includes("SECOND_EVENT") && html().includes("SECOND_CODE"));
  assert.ok(view._timelineHTML(view._payload.packages[0].timeline).includes("SECOND_EVENT"));
  assert.ok(!html().includes("FIRST_") && !html().includes(url));
  assert.equal(view._statusCounts().ready_for_pickup,1);
  assert.equal(view._statusCounts().delivered,0);
  assert.ok(html().includes("仅此账号 <b>1") && html().includes("多个账号可见 <b>1"));
  click();
  assert.deepEqual(view._visiblePackages(),[own]);
  assert.equal(view._statusCounts().all,1);
  view._visibility = "shared";
  assert.deepEqual(view._visiblePackages(),[second]);
  view._query = "FIRST";
  assert.equal(view._statusCounts().all,0);
  view._query = "";
  view._carrier = "Local";
  assert.equal(view._visiblePackages().length,0);
  view._carrier = "";
  await view._load(true);
  clearTimeout(view._feedbackTimer);
  assert.deepEqual(messages.slice(-2),[
    {type:"guotrace/packages",entry_ids:["b"],refresh:true,refresh_entry_id:"b"},
    {type:"guotrace/packages",entry_ids:["a","b"]}]);
  await view._activateAccount("all");
  assert.equal(view._statusCounts().all,2);
  assert.equal(view._visibility,"all");
  assert.ok(!html().includes("刷新当前账号") && html().includes("刷新全部账号"));
  await view._activateAccount("b");
  assert.ok(html().includes("刷新当前账号") && html().includes("刷新全部账号"));
  view._visibility = "only";
  view._query = "ONLY";
  const actions = {};
  view.shadowRoot.querySelectorAll = sel => sel === "[data-refresh]" ?
    ["current","all"].map(refresh => ({dataset:{refresh},
      addEventListener:(event, handler) => {actions[refresh] = handler;}})) : [];
  Card.prototype._bindEvents.call(view);
  await actions.all();
  clearTimeout(view._feedbackTimer);
  assert.deepEqual(messages.slice(-2), [
    {type:"guotrace/packages",entry_ids:["a","b"],refresh:true},
    {type:"guotrace/packages",entry_ids:["b"]},
  ]);
  assert.equal(view._activeAccount,"b");
  assert.equal(view._query,"ONLY");
  assert.equal(view._visibility,"only");
  assert.deepEqual(view._visiblePackages(),[own]);
  assert.ok(!html().includes("FIRST_") && html().includes("已刷新 2 个账号"));
  await actions.current();
  clearTimeout(view._feedbackTimer);
  assert.equal(messages.at(-2).refresh_entry_id, "b");
  assert.deepEqual(messages.at(-2).entry_ids, ["b"]);
  assert.equal(messages.at(-1).refresh, undefined);
  assert.equal(view._refreshFeedback([a, {...b,retry_after:29}]),"已刷新 1 个账号 · 1 个请在 29 秒后重试");
  assert.match(view._refreshFeedback([a, {...b,stale:true}]),/1 个同步失败/);
  assert.equal(view._refreshFeedback([a],["a","b"]),"已刷新 1 个账号 · 1 个不可用");
  assert.ok(html().includes("已刷新 1 个账号"));
  await view._activateAccount("all");
  console.log("CARD_REFRESH_CURRENT_AND_ALL_OK");
  console.log("CARD_SAME_PLATFORM_ACCOUNT_SCOPES_OK");

  let finish;
  view._hass.callWS = () => new Promise(resolve => {finish=resolve;});
  const oldLoad = view._activateAccount("a");
  view._hass.callWS = receive;
  await view._activateAccount("b");
  finish(snapshots.a);
  await oldLoad;
  assert.equal(view._activeAccount,"b");
  assert.equal(view._loading,false);
  assert.ok(!html().includes("FIRST_") && html().includes("ONLY_B"));
  view._hass.callWS = async () => {throw Error("offline");};
  await view._activateAccount("a");
  assert.ok(html().includes("无法读取") && !html().includes("ONLY_B"));
  assert.ok(html().includes('value="b"'));
  view._hass.callWS = async () => ({accounts:[],packages:[],revision:""});
  await view._activateAccount("b");
  assert.equal(view._activeAccount,"b");
  assert.equal(view._statusCounts().all,0);
  assert.ok(html().includes("当前账号暂无可用数据") && html().includes('value="a"'));
  view._hass.callWS = receive;
  await view._activateAccount("all");
  await view._activateAccount("a");
  assert.deepEqual(view._visiblePackages(),[first]);
  view.setConfig({entry_ids:["b"], show_account:false});
  assert.ok(!html().includes("FIRST_"));
  await view._load();
  assert.ok(!html().includes("Alias") && !html().includes("FIRST_"));
  assert.deepEqual(messages.at(-1).entry_ids,["b"]);
  assert.equal(view._statusCounts().all,2);
  assert.ok(!html().includes('data-visibility="shared"'));
  console.log("CARD_SWITCH_RACE_RECOVERY_AND_CONFIG_OK");

  // A matching copy from another platform does not count as a second
  // Cainiao account. Failure to compare must not discard the selected list.
  const other = {entry_id:"other",platform:"jd",account_name:"Other"};
  const mixed = {revision:"a:1|b:1|other:1",accounts:[a,b,other],
    packages:[{...first,linked_accounts:[a,b]},{...own,linked_accounts:[b,other]}]};
  view.setConfig({group_by:"account",show_account:false});
  view._hass.callWS = async msg => msg.entry_ids ? snapshots.b : mixed;
  await view._load();
  assert.equal(view._groups(view._visiblePackages())[0].label,"多个账号可见");
  await view._activateAccount("b");
  view._visibility = "only";
  assert.deepEqual(view._visiblePackages(),[own]);
  view._stateSignature = "updated";
  view._hass.callWS = async msg => {
    if (msg.entry_ids) return snapshots.b;
    throw Error("comparison unavailable");
  };
  await view._load();
  assert.equal(view._error,"");
  assert.equal(view._statusCounts().all,2);
  assert.ok(html().includes("暂时无法对比账号") && !html().includes("FIRST_"));
  assert.ok(!html().includes("Alias"));
  console.log("CARD_CROSS_PLATFORM_AND_COMPARISON_FAILURE_OK");
})().catch(error => { console.error(error); process.exitCode = 1; });

const test = require("node:test");
test("only an administrator sees the integration repair link on a confirmed reauth", () => {
  const view = new Card();
  view._config={warning_style:"full"};
  view._accountLabel=()=>"demo";
  view._hass={user:{is_admin:true}};
  const issue={reauth:true,warning:"renew"};
  assert.match(view._warnings([issue],[]), /href="\/config\/integrations\/integration\/guotrace"/);
  assert.doesNotMatch(view._warnings([{warning:"timeout"}],[]), /href=/);
  view._hass.user.is_admin=false;
  assert.doesNotMatch(view._warnings([issue],[]), /href=/);
});
test("summary requests counts only and discards stale or unexpected details", async () => {
  const view = freshCard();
  const calls = [];
  const response = {
    summary_only: true, pending_orders: 3, attention: 1, account_count: 2, retry_after: 0,
    counts: {total: 8, completed: 2, ready_for_pickup: 3, out_for_delivery: 1,
      in_transit: 1, exception: 0, unknown: 0, pending_shipment: 1, private: "SECRET"},
    packages: [{title:"SECRET"}], accounts:[{account_name:"SECRET"}],
  };
  let finish;
  view._hass = {callWS: async msg => {
    calls.push(msg);
    return msg.summary_only ? response : new Promise(resolve => {finish = resolve;});
  }};
  view.setConfig({display_mode:"full"});
  const pending = view._load();
  view.setConfig({display_mode:"summary",entry_ids:["one","two"]});
  await view._load();
  finish(response);
  await pending;
  assert.deepEqual(calls[1], {type:"guotrace/packages", summary_only:true, entry_ids:["one","two"]});
  assert.equal(calls.length, 2);
  assert.ok(!JSON.stringify(view._payload).includes("SECRET"));
  assert.ok(!view.shadowRoot.innerHTML.includes("SECRET"));
  assert.match(view.shadowRoot.innerHTML, /共 8 件 · 已完成 2 件/);
  assert.match(view.shadowRoot.innerHTML, /1 个账号需核对/);
  assert.match(view.shadowRoot.innerHTML, /待发货 1 件/);
  assert.match(view.shadowRoot.innerHTML, /待发货订单 3 笔/);
  view._hass.callWS = async () => {throw new Error("SECRET");};
  await view._load();
  assert.match(view.shadowRoot.innerHTML, /显示上次统计/);
  assert.ok(!view.shadowRoot.innerHTML.includes("SECRET"));
  view.setConfig({display_mode:"overview"});
  assert.ok(!view._listRequest().summary_only && !view._loaded);
});

test("summary rejects a legacy response without loading private details", async () => {
  const view = freshCard();
  view.setConfig({display_mode:"summary"});
  let requests = 0;
  view._hass = {callWS: async msg => {
    requests++;
    assert.ok(msg.summary_only);
    return {packages:[{title:"SECRET"}], accounts:[{account_name:"SECRET"}]};
  }};
  await view._load();
  assert.equal(requests, 1);
  assert.ok(!view._loaded && !JSON.stringify(view._payload).includes("SECRET"));
  assert.match(view.shadowRoot.innerHTML, /无法读取统计/);
});

test("late timeline results cannot update a different dialog or query another account", async () => {
  const view = freshCard();
  view.setConfig({entry_ids:["a","b"],show_location:false});
  view._activeAccount="b";
  const calls=[];
  let reply;
  view._hass={callWS: msg=>{calls.push(msg);return new Promise(resolve=>{reply=resolve;});}};
  const section={innerHTML:"",querySelector(){return null;}};
  const dialog=view._dialog={open:true,querySelector(){return section;}};
  await view._loadTimeline(dialog,{entry_id:"a",parcel_id:"other"});
  assert.equal(calls.length,0);
  const parcel={entry_id:"b",parcel_id:"demo",timeline:[]};
  const pending=view._loadTimeline(dialog,parcel);
  assert.deepEqual(calls,[{type:"guotrace/timeline",entry_id:"b",parcel_id:"demo"}]);
  view._dialog={};
  reply({state:"ready",timeline:[{text:"PRIVATE_OLD"}]});
  await pending;
  assert.ok(!section.innerHTML.includes("PRIVATE_OLD"));
  view._dialog=dialog;
  const second=view._loadTimeline(dialog,parcel);
  reply({state:"ready",timeline:[{text:"<sample>",location:"PRIVATE_LOCATION"}]});
  await second;
  assert.ok(section.innerHTML.includes("&lt;sample&gt;"));
  assert.ok(!section.innerHTML.includes("PRIVATE_LOCATION"));
  await view._loadTimeline(dialog,{...parcel,timeline:eventList});
  assert.equal(calls.length,2);
  assert.match(section.innerHTML,/NEWER/);
});

test("follow settings isolate account defaults, explicit choices and merged parcels", async () => {
  const view=freshCard(), calls=[];
  view.setConfig({display_mode:"full"});
  view._loaded=true;
  const account={entry_id:"a",account_name:"daily",follow_all:false};
  const a={entry_id:"a",parcel_id:"1",followed:false,override:false};
  const b={entry_id:"b",parcel_id:"2",followed:false,override:false};
  const manual={entry_id:"a",parcel_id:"3",followed:false,override:true};
  const row={entry_id:"a",linked_accounts:[a,b],canonical_status:"in_transit"};
  view._payload={accounts:[account],packages:[row,{...row,linked_accounts:[manual]}]};
  view._hass={user:{id:"demo",is_admin:true},callWS:async message=>{
    calls.push(message);
    if(message.scope==="account") return {follow_all:true};
    return {followed:true,override:true,parcel_id:message.parcel_id};
  }};
  assert.match(view._followStar(row),/按账号设置关注/);
  assert.match(view._managementBar(),/只看已关注/);
  view._followOnly=true;
  assert.equal(view._matchingPackages().length,0);
  await view._changeFollow(account,"follow",{},()=>{});
  assert.equal(a.followed,true);
  assert.equal(b.followed,false);
  assert.equal(manual.followed,false);
  assert.deepEqual(view._matchingPackages(),[row]);
  await view._changeFollow(b,"follow",{},()=>{});
  assert.deepEqual(calls[1],{type:"guotrace/follow",entry_id:"b",scope:"parcel",parcel_id:"2",action:"follow"});
  assert.equal(b.followed,true);
  view._hass.user.is_admin=false;
  assert.equal(view._followStar(row),"");
  await view._changeFollow(b,"unfollow",{},()=>{});
  assert.equal(calls.length,2);
});

test("map distinguishes observed cities from forecasts and avoids addresses", async () => {
  const fs = require("node:fs");
  const file = require.resolve("../custom_components/guotrace/frontend/guotrace-map.js");
  const {cityIndex,routeFor} = await import("data:text/javascript;base64,"+fs.readFileSync(file).toString("base64"));
  const {cities} = require("../custom_components/guotrace/frontend/guotrace-atlas.json");
  const find = cityIndex(cities);
  const transit = {canonical_status:"in_transit"};
  assert.equal(find("南京路小区",true),null);
  assert.equal(find("如有疑问请联系客服【上海】"),null);
  const path = p => routeFor({...transit,...p},find,Date.parse);
  const r = path({timeline:[
    {text:"【福州市】已揽收",time:"2026-12-12"},
    {text:"快件离开【金华市转运中心】，正在发往宁波市",time:"2026-12-14"},
    {text:"快件在温州分拨中心",time:"2026-12-13"},
  ]});
  assert.deepEqual(r.points.map(p=>p.name),["福州","温州","金华"]);
  assert.equal(r.current.name,"金华");
  assert.equal(r.next.name,"宁波");
  assert.equal(path({latest_event:"正在发往宁波市"}).current,undefined);
  assert.equal(path({latest_event:"已发货",destination_city:"苏州市"}).points.length,0);
  const item = {latest_event:"运输中",route_cities:["深圳","深圳市","广州"],predicted_cities:["广州","武汉"],destination_city:"郑州"};
  assert.deepEqual(path(item).points.map(p=>p.name),["深圳","广州"]);
  assert.deepEqual(path(item).plan.map(p=>p.name),["武汉","郑州"]);
  assert.deepEqual(path({...item,canonical_status:"delivered"}).plan,[]);
  assert.deepEqual(path({latest_event:"已送达，收件人：上海"}).points,[]);
});

test("map is opt-in on full cards and respects visibility, summary and ETA controls", () => {
  const view=freshCard();
  const row={canonical_status:"in_transit",title:"sample",latest_event:"承运商预计【12月15日】到达。"};
  view.setConfig({display_mode:"map",map_height:77,map_width:91,map_columns:7});
  assert.equal(view._mapMode,true);
  assert.deepEqual([view._config.map_width,view._config.map_height,view._config.map_columns],[75,320,4]);
  assert.match(view.shadowRoot.innerHTML,/class="gt-map-layout"/);
  assert.match(view._renderParcel(row),/物流预计 12月15日到达/);
  assert.doesNotMatch(view._renderParcel({...row,latest_event:"预计明天到达上海分拨中心"}),/物流预计/);
  assert.doesNotMatch(view._renderParcel({...row,canonical_status:"delivered",estimated_delivery:"明天"}),/平台预计/);
  for (const cfg of [{show_location:false},{show_map:false},{display_mode:"overview"},{display_mode:"summary"}]) {
    view.setConfig({display_mode:"map",...cfg,show_eta:false});
    assert.equal(view._mapMode,false);
    assert.doesNotMatch(view._managementBar(),/gt-map-switch/);
    assert.doesNotMatch(view._renderParcel({...row,estimated_delivery:"明天"}),/平台预计|物流预计|gt-locate/);
    assert.doesNotMatch(view.shadowRoot.innerHTML,/class="gt-map-layout"/);
  }
});
test("management controls require an administrator and respect account filters", () => {
  const view=freshCard();
  view.setConfig({display_mode:"full"});
  view._loaded=true;
  view._payload={accounts:[],hidden_items:[{visibility_id:"test"}],packages:[
    {entry_id:"a",canonical_status:"exception",visibility_id:"1"},
    {entry_id:"b",canonical_status:"returned",visibility_id:"2"},
  ]};
  view._activeAccount="a";
  view._hass={user:{is_admin:false}};
  assert.match(view._managementBar(),/gt-map-switch/);
  assert.doesNotMatch(view._managementBar(),/data-manage|已隐藏|管理包裹|清理异常/);
  view._hass.user.is_admin=true;
  assert.match(view._managementBar(),/清理异常 · 1/);
  assert.match(view._managementBar(),/已隐藏 · 1/);
  view.setConfig({display_mode:"summary"});
  assert.doesNotMatch(view.shadowRoot.innerHTML,/data-manage/);
});


{
  const view = freshCard();
  const config = {layout:"list", density:"compact", show_account:false, account_selector:"name"};
  view.setConfig(config);
  const order = {title:"test <item>",status:"已下单",source:"taobao",date:"2026-12-12",
    image_url:url,kind:"pending_shipment",visibility_id:"hash"};
  const accounts = ["a","b"].map(entry_id=>({entry_id,platform:"cainiao",account_name:"Family <1>",
    untracked_orders:entry_id==="a" ? [order] : []}));
  view._payload={accounts,packages:[]};
  view._loaded=true;
  view._render();
  const html=()=>view.shadowRoot.innerHTML;
  assert.match(html(),/菜鸟 · Family &lt;1&gt; \(1\)/);
  assert.match(html(),/菜鸟 · Family &lt;1&gt; \(2\)/);
  assert.ok(!html().replace(/<select[\s\S]*?<\/select>/g,"").includes("Family"));
  assert.ok(html().includes("test &lt;item&gt;") && html().includes(url));
  assert.match(html(),/淘宝 · 待发货 · 1 笔/);
  assert.ok(!html().includes("京东已同步") && !html().includes('data-hide-order="hash"'));
  assert.equal(view._statusCounts().all,0);
  view._activeAccount="b";
  view._render();
  assert.ok(!html().includes("test &lt;item&gt;"));
  view._activeAccount="all";
  view.setConfig({...config,display_mode:"full",account_selector:"number"});
  view._hass={user:{is_admin:true}};
  view._render();
  assert.ok(!html().includes("Family") && html().includes('data-hide-order="hash"'));
  view._query="other";
  view._render();
  assert.ok(!html().includes("test &lt;item&gt;"));
  view._query="";
  view._activeStatus="pending_shipment";
  view._render();
  assert.ok(html().includes("test &lt;item&gt;"));
  view.setConfig({...config,show_untracked_orders:false});
  view._render();
  assert.ok(!html().includes("test &lt;item&gt;"));
  console.log("CARD_PENDING_ORDERS_AND_SELECTOR_NAMES_OK");
}

test("unavailable accounts keep their HA name without borrowing parcels or ignoring scope", async () => {
  const view = freshCard();
  const device = {name:"Offline & Co",config_entries:["b"],manufacturer:"GuoTrace Community",
    model:"京东订单 parcel account",identifiers:[["guotrace","hidden-id"]]};
  const a = {entry_id:"a",platform:"jd",account_name:"Online"};
  let ready = false;
  const hass = {states:{},devices:{device, duplicate:{...device}, unrelated:{...device,name:"Other",identifiers:[["other","x"]]},
    disabled:{...device, name:"Disabled", config_entries:["d"],disabled_by:"user"}},
    callWS:async msg=>{
      const scoped=msg.entry_ids?.includes("b") && msg.entry_ids.length===1;
      return {accounts:[...scoped?[]:[a], ...ready?[{...a,entry_id:"b",account_name:"Recovered"}]:[]],
        packages:scoped?[]:[{entry_id:"a",canonical_status:"in_transit",title:"Only A"}]};
    }};
  view.setConfig({display_mode:"overview",show_account:false,account_selector:"name"});
  view.hass=hass;
  await view._load();
  assert.equal(view._menuAccounts().length,2);
  const html=()=>view.shadowRoot.innerHTML;
  assert.match(html(),/京东订单 · Offline &amp; Co（未同步）/);
  assert.doesNotMatch(html(),/hidden-id|Disabled|Other/);
  await view._activateAccount("b");
  assert.match(html(),/暂无同步数据/);
  assert.match(html(),/<b>—<\/b>/);
  assert.doesNotMatch(html(),/Only A/);
  ready=true;
  await view._load();
  assert.match(html(),/Recovered/);
  assert.doesNotMatch(html(),/未同步|Offline/);
  ready=false;
  view.setConfig({entry_ids:["a"]});
  await view._load();
  assert.doesNotMatch(html(),/Offline|未同步/);
  view.setConfig({display_mode:"summary"});
  assert.deepEqual(view._registeredAccounts(hass),[]);
});

test("logistics dialog labels Cainiao supplements and escapes provider text", () => {
  const view = freshCard();
  const events = [{text:"签收", time:"2026-12-12 10:00"}];
  assert.match(view._timelineHTML(events,"ready",0,"cainiao","<demo>"), /菜鸟补查 · &lt;demo&gt;/);
  assert.doesNotMatch(view._timelineHTML(events), /菜鸟补查/);
});

test("opening pickup details rechecks even when older traces exist", async () => {
  const view = freshCard();
  view.setConfig({});
  const calls=[];
  const status={textContent:"待取件"};
  let removed=false;
  const section={innerHTML:"",querySelector(){return null;}};
  const dialog=view._dialog={open:true,querySelector(selector){
    if(selector===".pickup") return {remove(){removed=true;}};
    if(selector===".status-label")return status;
    return section;
  }};
  view._hass={callWS: async msg=>{calls.push(msg);return {
    state:"ready",pickup_confirmed:true,timeline:[{text:"已取件"}]
  };}};
  await view._loadTimeline(dialog,{parcel_id:"p",entry_id:"demo",source:"cainiao",
    canonical_status:"ready_for_pickup",timeline:[{text:"旧记录"},{text:"驿站代签"}]});
  assert.equal(calls.length,1);
  assert.ok(removed && status.textContent==="已取件" && section.innerHTML.includes("已取件"));
});


test("empty direct scope and missing PDD traces explain the relevant account setting", () => {
  const view = freshCard();
  view._accountScope = "direct";
  view._payload = {scope_counts:{direct:0,linked:1,uncertain:1}};
  assert.match(view._visibilityFilter(), /传感器统计范围/);
  view._payload.scope_counts.linked = view._payload.scope_counts.uncertain = 0;
  assert.doesNotMatch(view._visibilityFilter(), /传感器统计范围/);
  for (const [key, pattern] of [["off", /未开启补查/], ["unavailable", /来源不可用/],
                               ["paused", /暂停/], ["ready", /已配置菜鸟补查/]]) {
    assert.match(view._timelineHTML([], "no_trace", 0, "", "", key), pattern);
    assert.doesNotMatch(view._timelineHTML([], "authentication", 0, "", "", key), pattern);
  }
  assert.doesNotMatch(view._timelineHTML([], "empty"), /菜鸟/);
});

test("bound phone tabs request separate snapshots and reset when switching accounts", async () => {
  for (const display_mode of ["full", "overview"]) {
    const view = freshCard();
    view.setConfig({display_mode, show_account:true, show_status_filter:false});
    const accounts = ["a", "b"].map(entry_id => ({entry_id,platform:"cainiao",account_name:"user"+entry_id}));
    const calls = [];
    const row = (entry_id,account_scope) => ({entry_id, account_scope, source:"cainiao",
      account_name:"user"+entry_id, title:entry_id+"_"+account_scope, canonical_status:"in_transit"});
    view._hass = {callWS:async message => {
      calls.push(message);
      if (!message.entry_ids) return {accounts, packages:[row("a","direct"),row("b","direct")]};
      const id = message.entry_ids[0], scope = message.account_scope || "direct";
      return {scope_counts:{direct:1,linked:45,uncertain:1},accounts:accounts.filter(a=>a.entry_id===id),
        packages:[row(id,scope),row(id,scope==="direct" ? "linked" : "direct")]};
    }};
    await view._load();
    await view._activateAccount("b");
    const html=()=>view.shadowRoot.innerHTML;
    assert.ok(html().includes("b_direct") && !html().includes("b_linked") && !html().includes("a_direct"));
    assert.ok(html().includes("关联号码 <b>45") && html().includes("待确认 <b>1"));
    assert.ok(!html().includes("仅此账号"));
    const actions = {};
    view.shadowRoot.querySelector = () => null;
    view.shadowRoot.querySelectorAll = sel => sel==="[data-scope]" ?
      ["direct","linked","uncertain"].map(scope=>({dataset:{scope},addEventListener:(_,fn)=>{actions[scope]=fn;}})) : [];
    Card.prototype._bindEvents.call(view);
    await actions.linked();
    assert.equal(calls.at(-1).account_scope,"linked");
    assert.ok(html().includes("b_linked") && !html().includes("b_direct"));
    assert.ok(!html().includes("userb · 多账号可见"));
    await actions.uncertain();
    assert.ok(html().includes("b_uncertain") && !html().includes("b_linked"));
    await view._activateAccount("a");
    assert.equal(calls.at(-1).account_scope,undefined);
    assert.ok(html().includes("a_direct") && !html().includes("b_uncertain"));
    await view._activateAccount("all");
    assert.equal(view._visiblePackages().length,2);
    assert.ok(!html().includes("data-scope="));
  }
});


test("PDD pre-shipment orders have a separate tab, search and no parcel count", () => {
  const view = freshCard();
  view.setConfig({show_account:true});
  view._payload = {accounts:[{entry_id:"p",platform:"pdd",account_name:"Test",
    untracked_orders:["sample A", "sample B"].map(title=>({title,kind:"pending_shipment",source:"pdd",
      status:"拼单成功，待发货",image_url:url,date:"2026-12-13T01:00:00+08:00"}))}],
    packages:[{entry_id:"p",canonical_status:"in_transit",title:"parcel in transit"}]};
  view._render();
  const html=()=>view.shadowRoot.innerHTML;
  assert.ok(html().includes("拼多多 · Test · 待发货 · 2 笔") && html().includes("<b>2 笔</b>"));
  assert.equal(view._statusCounts().all,1);
  view._activeStatus="pending_shipment";
  view._query="sample B";
  view._render();
  assert.ok(html().includes("sample B") && html().includes(url) && html().includes("<b>1 笔</b>"));
  assert.ok(!html().includes("sample A") && !html().includes("parcel in transit"));
  view.setConfig({show_untracked_orders:false});
  view._render();
  assert.ok(!html().includes("sample B") && !html().includes('data-status="pending_shipment"'));
});


test("PDD history is separate, searchable and collapsed without hiding pending orders", () => {
  const view = freshCard();
  view.setConfig({show_account:true});
  view._payload = {accounts:[{entry_id:"p", platform:"pdd", account_name:"Test",
    order_summary:{visible:21,history_pages:3,history_complete:1,without_tracking:2},
    untracked_orders:[
      {title:"sample A", kind:"pending_shipment", source:"pdd", status:"待发货"},
      {title:"sample B", kind:"order", source:"pdd", status:"已取消"}
    ]}], packages:[]};
  view._render();
  const html=()=>view.shadowRoot.innerHTML;
  assert.ok(html().includes("待发货 · 1 笔") && html().includes("1 笔订单未提供运单号"));
  assert.ok(html().includes("已读取 21 笔订单（3 页）"));
  assert.match(html(), /data-key="order-p" open/);
  assert.doesNotMatch(html(), /data-key="order-p-history" open/);
  view._query="sample B";
  view._render();
  assert.ok(!html().includes("sample A"));
  assert.match(html(), /data-key="order-p-history" open/);
  view._activeStatus="pending_shipment";
  assert.equal(view._renderUntrackedOrders(view._payload.accounts),"");
});


test("pickup code needs a platform value and a visible pickup section", () => {
  const view = freshCard();
  const waiting = {canonical_status:"ready_for_pickup",pickup_code:"SAMPLE_CODE",pickup_station:"示例驿站"};
  view.setConfig({});
  assert.ok(view._renderParcel(waiting).includes('aria-label="取件码 SAMPLE_CODE"'));
  assert.ok(!view._renderParcel({...waiting,pickup_code:""}).includes('aria-label="取件码'));
  view.setConfig({show_pickup:false});
  assert.ok(!view._renderParcel(waiting).includes("SAMPLE_CODE"));
});

test("station groups keep same-code parcels distinct and honor privacy", () => {
  const view = freshCard();
  const a = {canonical_status:"ready_for_pickup", pickup_code:"A-1567", pickup_station:"示例站"};
  const parcels = [a, {...a, title:"other"}, {canonical_status:"in_transit"}];
  view.setConfig({group_by:"station"});
  const groups = view._groups(parcels);
  assert.equal(groups[0].label, "示例站");
  assert.equal(groups[0].parcels.length, 2);
  assert.ok(view._renderParcel(a).includes("copy-pickup"));
  view.setConfig({group_by:"station",show_pickup:false});
  assert.equal(view._groups(parcels)[0].label, "待取包裹");
  assert.ok(!view._renderParcel(a).includes("copy-pickup"));
});

test("pickup list only combines unambiguous codes for the same account and station", () => {
  const view = freshCard();
  view.setConfig({show_platform:false});
  const p = {canonical_status:"ready_for_pickup", pickup_station:"<北门>", pickup_code:"A-123",entry_id:"a"};
  view._payload = {accounts:[{entry_id:"a",account_name:"甲",platform:"jd"},{entry_id:"b",account_name:"乙"}],
    packages:[p, {...p}, {...p,entry_id:"b"}, {...p,account_scope:"linked"}, {...p,pickup_code:""},
      {...p,pickup_station:"南门"},{...p,canonical_status:"delivered"}]};
  assert.equal(view._pickupItems().length,6);
  const html = view._pickupSheet(view._pickupItems());
  assert.equal((html.match(/class="pickup-ticket"/g)||[]).length,5);
  assert.ok(html.includes("甲 · 2 件") && html.includes("乙 · 1 件"));
  assert.ok(html.includes("未提供取件码") && html.includes("&lt;北门&gt;") && !html.includes("京东"));
  view._activeAccount = "b";
  assert.equal(view._pickupItems().length,1);
  view.setConfig({show_account:false});
  assert.ok(!view._pickupSheet(view._pickupItems()).includes("乙"));
  for (const config of [{show_pickup:false},{display_mode:"summary"},{show_pickup_list:false}]) {
    view.setConfig(config);
    assert.equal(view._pickupItems().length,0);
    assert.ok(!view._managementBar().includes("pickup-list-open"));
  }
});

test("retention filters closed orders before search, grouping and account counts", () => {
  const rows = [
    ...["退款成功", "已退款", "交易关闭", "已取消", "已完成", "待评价", "交易成功"].map(
      (status, i) => ({title:"archived"+i, status, kind:"order", date:ago(120), image_url:url})
    ),
    {title:"recent", kind:"order", status:"退款成功", date:ago(1)},
    {title:"pending", kind:"pending_shipment", status:"待发货", date:ago(90)},
    {title:"processing", kind:"order", status:"退款中", date:ago(120)},
    {title:"no date", kind:"order", status:"已取消", date:"", updated_at:ago(120)}
  ];
  const payload = {accounts:[{entry_id:"a",platform:"pdd",untracked_orders:rows,
    order_summary:{without_tracking:rows.length}}],packages:[]};
  const view = freshCard(), history = freshCard();
  view._payload = history._payload = payload;
  history.setConfig({completed_days:0,order_batch_size:20});
  view.setConfig({completed_days:7});
  const html = () => view.shadowRoot.innerHTML;
  assert.ok(!html().includes("archived") && !html().includes(url));
  assert.ok(html().includes("2 笔订单未提供运单号") && html().includes("3 笔无运单号"));
  assert.ok(html().includes("recent") && html().includes("pending") && !html().includes("no date"));
  assert.ok(html().includes("processing") && html().includes("待发货 · 1 笔"));
  assert.equal(view._statusCounts().all,0);
  view._query="archived";
  view._render();
  assert.ok(!html().includes('class="order-item"'));
  view._query="";
  view.setConfig({show_completed:false,display_mode:"overview",untracked_mode:"all"});
  assert.ok(!html().includes("archived") && !html().includes("recent") && !html().includes("no date"));
  assert.ok(html().includes("processing") && html().includes("pending"));
  history._render();
  assert.ok(history.shadowRoot.innerHTML.includes("archived0"));
  assert.ok(history.shadowRoot.innerHTML.includes("no date"));
  assert.equal(payload.accounts[0].untracked_orders.length,11);
});

test("expiry uses the real order date and removes empty groups and JD fallback counts", () => {
  const view = freshCard();
  const closed = {title:"expired", status:"已完成", date:ago(90)};
  view._payload = {accounts:[{entry_id:"j",platform:"jd",order_summary:{without_tracking:1},
    untracked_orders:[closed]}],packages:[]};
  view.setConfig({completed_days:7});
  const html=()=>view.shadowRoot.innerHTML;
  assert.ok(!html().includes("expired") && !html().includes("无运单号") && !html().includes('class="order-note"'));
  view._payload.accounts[0].untracked_orders=[
    {...closed, title:"late refund",status:"退款成功",completed_at:ago(1)},
    {...closed, title:"seconds",date:Math.floor(Date.now()/1000)-60},
    {...closed, title:"millis",date:String(Date.now()-60_000)},
    {...closed, title:"ambiguous",date:"12/06 09:35"},
    {...closed, title:"old",date:"2020年05月01日 12:31"},
    {...closed, title:"fallback",date:"下单时间：2020-01-02 00:45:00"}
  ];
  view._render();
  assert.ok(html().includes("late refund") && html().includes("seconds") && html().includes("millis"));
  assert.ok(html().includes("ambiguous"));
  assert.ok(!html().includes(">old<") && !html().includes(">fallback<"));
});

test("a panel open across the 14-day cutoff drops only finished records", () => {
  const now = Date.now;
  let cursor = Date.parse("2026-12-13T09:00:00+08:00");
  Date.now = () => cursor;
  try {
    const view = freshCard();
    view._payload = {
      accounts:[{entry_id:"p", platform:"pdd",untracked_orders:[
        {kind:"order", title:"boundary", status:"退款成功", date:ago(14)},
        {kind:"order", title:"current", status:"退款中", date:ago(100)},
        {kind:"pending_shipment", title:"waiting", status:"待发货", date:ago(60)}
      ]}],
      packages:[
        {entry_id:"p",canonical_status:"delivered",signed_time:ago(14)},
        {entry_id:"p",canonical_status:"cancelled",latest_time:ago(30)},
        {entry_id:"p",canonical_status:"unknown",raw_status:"退款成功",latest_time:ago(90)},
        ...["in_transit","out_for_delivery","ready_for_pickup","exception"].map(
          canonical_status => ({entry_id:"p",canonical_status,latest_time:ago(50)}))
      ]
    };
    view.setConfig({completed_days:14});
    assert.equal(view._statusCounts().all,5);
    assert.ok(view.shadowRoot.innerHTML.includes("boundary"));
    cursor += 60000;
    view._updateLabel();
    assert.equal(view._statusCounts().all,4);
    assert.equal(view._statusCounts().exception,1);
    assert.ok(!view.shadowRoot.innerHTML.includes("boundary"));
    assert.ok(view.shadowRoot.innerHTML.includes("current") && view.shadowRoot.innerHTML.includes("waiting"));
  } finally {
    Date.now = now;
  }
});

test("legacy PDD after-sales with waybills but no dates cannot bypass a 14-day limit", () => {
  const view = freshCard();
  const rows = Array.from({length:44},(_,i) => {
    const label = i % 2 ? "退款成功" : "换货/补寄成功";
    return {entry_id:"p", source:"pdd",tracking_number:"SAMPLE"+i, title:"past"+i,
      canonical_status:"unknown", raw_status:i%3 ? label : "", latest_event:label,
      latest_time:"", signed_time:"", first_seen_at:ago(1), last_seen_at:ago(0)};
  });
  const active = ["退款中","待商家确认","换货/补寄中","物流状态待确认"]
    .map(raw_status=>({entry_id:"p",source:"pdd",canonical_status:"unknown",raw_status,order_time:ago(30)}));
  view._payload = {accounts:[{entry_id:"p",platform:"pdd"}],packages:[...rows,...active]};
  view.setConfig({completed_days:14});
  assert.equal(view._statusCounts().unknown,4);
  assert.ok(!view.shadowRoot.innerHTML.includes("past"));
  view._query="past";
  assert.equal(view._accountFilteredPackages().length,0);
  view.setConfig({completed_days:0});
  assert.equal(view._statusCounts().unknown,48);
  view.setConfig({show_completed:false});
  assert.equal(view._statusCounts().unknown,4);
});

test("order time is a fallback for closed PDD shipments and never an invented delivery date", () => {
  const view = freshCard();
  const base={entry_id:"p",source:"pdd",canonical_status:"unknown",raw_status:"退款成功",
    latest_event:"退款成功", order_time:ago(40),last_seen_at:ago(1)};
  view._payload={accounts:[{entry_id:"p", platform:"pdd"}],packages:[
    {...base,title:"old"},
    {...base,title:"old replacement",raw_status:"换货／补寄成功",latest_event:""},
    {...base,title:"new",order_time:ago(1)},
    {...base,title:"just refunded",refunded_at:ago(1)},
    {...base,title:"in transit",canonical_status:"in_transit"},
    {...base,title:"to collect",canonical_status:"ready_for_pickup",pickup_code:"demo"},
    {...base,title:"undated completion",canonical_status:"delivered",raw_status:"交易成功",order_time:""},
    {...base,title:"new completion",canonical_status:"delivered",signed_time:ago(1)}
  ]};
  view.setConfig({completed_days:14});
  assert.deepEqual(view._basePackages().map(p=>p.title),["new","just refunded","in transit","to collect","new completion"]);
  assert.ok(!view._renderParcel(view._basePackages()[0]).includes("签收时间"));
});

test("personal notes are escaped, searchable, and discarded on user or privacy changes", async () => {
  const view = freshCard();
  const calls = [];
  const row = {entry_id:"a", parcel_id:"p", title:"test", canonical_status:"in_transit",
    note:"<img onerror=boom> 私人提醒", note_revision:"demo"};
  const callWS = async msg => {
    calls.push(msg);
    return {accounts:[{entry_id:"a", platform:"jd"}], packages:[row]};
  };
  view.hass = {user:{id:"u"},callWS};
  await view._load();
  assert.equal(calls[0].include_notes,true);
  assert.ok(view._renderParcel(row).includes("&lt;img onerror=boom&gt; 私人提醒"));
  assert.ok(!view.shadowRoot.innerHTML.includes("<img onerror"));
  assert.ok(view._noteEditor(row).includes("note-edit"));
  assert.equal(view._noteEditor({...row, note_revision:undefined}),"");
  view._query = "私人提醒";
  assert.equal(view._matchingPackages().length,1);
  view.hass = {user:{id:"other"},callWS};
  assert.equal(view._query,"");
  assert.deepEqual(view._payload.packages,[]);
  assert.ok(!view.shadowRoot.innerHTML.includes("私人提醒"));
  view.setConfig({show_notes:false});
  await view._load();
  assert.ok(!calls.at(-1).include_notes);
  assert.ok(!view.shadowRoot.innerHTML.includes("私人提醒"));
  assert.equal(view._noteEditor(row),"");
  view._query = "私人提醒";
  assert.equal(view._matchingPackages().length,0);
  view.setConfig({show_details:false,show_timeline:false});
  await view._load();
  assert.ok(!calls.at(-1).include_notes && !view._notesEnabled);
  view.setConfig({display_mode:"summary"});
  await view._load();
  assert.deepEqual(calls.at(-1),{type:"guotrace/packages",summary_only:true});
  assert.ok(!view.shadowRoot.innerHTML.includes("私人提醒"));
  assert.equal(view._noteEditor(row),"");
});

test("switching HA users discards a late response with notes", async () => {
  const view = freshCard();
  let finish;
  view.hass = {user:{id:"one"},callWS: () => new Promise(resolve=>{finish=resolve;})};
  const pending = view._load();
  view.hass = {user:{id:"two"},callWS:async()=>({accounts:[],packages:[]})};
  await view._load();
  finish({accounts:[{entry_id:"a"}],packages:[{entry_id:"a",note:"SECRET"}]});
  await pending;
  assert.deepEqual(view._payload.packages,[]);
  assert.ok(!view.shadowRoot.innerHTML.includes("SECRET"));
});

test("legacy servers can display parcels and failed refreshes never repeat on timeout", async () => {
  const view = freshCard();
  const calls = [];
  view.hass = {user:{id:"u"}, callWS:async msg=>{
    calls.push(msg);
    if (msg.include_notes) throw {code:"invalid_format"};
    return {accounts:[],packages:[]};
  }};
  await view._load();
  assert.equal(view._error,"");
  assert.equal(calls.length,2);
  assert.ok(!calls[1].include_notes && !view._notesEnabled);
  await view._load();
  assert.equal(calls.length,3);
  view.hass = {user:{id:"u"}, connection:{}, callWS:async msg=>{
    calls.push(msg);
    throw {code:"timeout"};
  }};
  await view._load(true);
  assert.equal(calls.length,4);
  assert.ok(calls[3].refresh && calls[3].include_notes && view._error);
});

test("note title replaces the displayed name without losing search or leaking the original", async () => {
  const card = freshCard();
  const row = {entry_id:"a",parcel_id:"p",title:"商品原名",note:"礼物 <A>",note_mode:"replace",
    note_revision:"test",canonical_status:"in_transit"};
  card._hass={user:{id:"u"}};
  card._payload.packages=[row];
  assert.match(card._noteEditor(row),/替换包裹名称/);
  assert.doesNotMatch(card._noteEditor({...row,note_mode:undefined}),/替换包裹名称/);
  for (const detail of [false,true]) {
    const html=card._renderParcel(row,detail);
    assert.match(html,/<h4>礼物 &lt;A&gt;<\/h4>/);
    assert.doesNotMatch(html,/商品原名|parcel-note|<A>/);
  }
  for (const query of ["商品原名","礼物"]) {
    card._query=query;
    assert.equal(card._matchingPackages().length,1);
  }
  assert.equal(card._parcelTitle(row),"礼物 <A>");
  assert.equal(card._parcelTitle({...row,note:""}),"商品原名");
  assert.equal(row.title,"商品原名");
  card._config.show_notes=false;
  assert.equal(card._parcelTitle(row),"商品原名");
  assert.doesNotMatch(card._renderParcel(row),/礼物/);
});

test("note edits require explicit save and use the last known revision", async t => {
  const view = freshCard();
  const row = {entry_id:"a",parcel_id:"b",note:"first",note_revision:"v1"};
  view._payload.packages = [row];
  const requests = [], notices = [];
  const previous = window.dispatchEvent;
  t.after(()=>{window.dispatchEvent=previous;});
  window.dispatchEvent = event => notices.push(event);
  view._hass = {user:{id:"u"},callWS:async msg=>{
    requests.push(msg);
    if (msg.note === "conflict") throw {code:"note_conflict", message:"sensitive"};
    return {note:msg.note,note_revision:msg.note ? "v2" : "",note_mode:msg.note_mode};
  }};
  const field = {focus(){}};
  const nodes = {'input[type="text"]':field,".note-edit":{focus(){}},".note-read":{},p:{},strong:{},
    ".note-status":{},".note-clear":{},".note-cancel":{},".note-save":{},".note-fields":{}};
  const find = key => nodes[key];
  nodes[".note-fields"].querySelector = nodes[".note-read"].querySelector = find;
  nodes[".note-box"] = Object.assign(new EventTarget(),{querySelector:find});
  view._dialog = Object.assign(new EventTarget(),{open:true,querySelector:find});
  view._bindNoteEditor(view._dialog,row);
  const edit = nodes[".note-edit"].onclick;
  const save = () => nodes[".note-save"].onclick({preventDefault(){},defaultPrevented:true});
  const mayClose = () => view._dialog.dispatchEvent(new Event("cancel",{cancelable:true}));
  const enter = opts => field.onkeydown({key:"Enter",stopPropagation(){},preventDefault(){},...opts});
  edit();
  nodes[".note-clear"].onclick();
  nodes[".note-cancel"].onclick();
  assert.equal(requests.length,0);
  assert.equal(field.value,"first");
  edit();
  field.value="  edited ";
  assert.equal(mayClose(),false);
  await enter({isComposing:true});
  await enter({keyCode:229});
  assert.equal(requests.length,0);
  const inFlight = save();
  assert.equal(nodes[".note-save"].disabled,true);
  assert.equal(mayClose(),false);
  await save();
  await inFlight;
  assert.equal(mayClose(),true);
  assert.equal(requests.length,1);
  assert.equal(nodes[".note-save"].disabled,false);
  assert.deepEqual(requests[0],{type:"guotrace/set_note",entry_id:"a",parcel_id:"b",
    note:"edited",note_revision:"v1"});
  assert.equal(row.note,"edited");
  assert.equal(notices[0].type,"guotrace-notes-changed");
  assert.equal(notices[0].detail,undefined);
  edit();
  field.value="conflict";
  await enter({});
  assert.equal(row.note,"edited");
  assert.equal(field.value,"conflict");
  assert.match(nodes[".note-status"].textContent,/本次未保存/);
  assert.doesNotMatch(nodes[".note-status"].textContent,/sensitive/);
  assert.equal(mayClose(),false);
  nodes[".note-clear"].onclick();
  await save();
  assert.equal(requests[2].note_revision,"v2");
  assert.equal(row.note,"");
  assert.equal(mayClose(),true);
  const heading=nodes[".parcel-content h4"]={};
  const replacement=nodes['[value="replace"]']={};
  nodes['[value="below"]']={};
  nodes[".note-mode"]={querySelector:find};
  Object.assign(row,{title:"原名",note:"礼物",note_mode:"below"});
  view._dialog=Object.assign(new EventTarget(),{open:true,querySelector:find});
  view._bindNoteEditor(view._dialog,row);
  nodes[".note-edit"].onclick();
  replacement.checked=true;
  assert.equal(mayClose(),false);
  nodes[".note-cancel"].onclick();
  assert.equal(heading.textContent,"原名");
  nodes[".note-edit"].onclick();
  assert.equal(replacement.checked,false);
  replacement.checked=true;
  await save();
  assert.equal(requests.at(-1).note_mode,"replace");
  assert.equal(heading.textContent,"礼物");
  assert.equal(nodes.p.textContent,"");
  assert.equal(row.title,"原名");
  nodes[".note-edit"].onclick();
  assert.equal(replacement.checked,true);
  nodes[".note-clear"].onclick();
  await save();
  assert.equal(requests.at(-1).note_mode,"below");
  assert.equal(heading.textContent,"原名");
  nodes[".note-edit"].onclick();
  field.value="retry";
  view._hass.callWS=async()=>{throw {code:"save_failed"};};
  await save();
  assert.equal(field.value,"retry");
  assert.match(nodes[".note-status"].textContent,/本地存储空间/);
  assert.equal(mayClose(),false);
  nodes[".note-cancel"].onclick();
  assert.equal(mayClose(),true);
});

test("compact dashboard excludes finished history, full page keeps recent completions", () => {
  const overview = freshCard(), full = freshCard();
  const cfg = {layout:"list",density:"compact",completed_days:14,show_untracked_orders:true,
    max_items:5,card_height:360,sort_by:"status",show_group_heading:false};
  const order = {kind:"order",title:"old",status:"退款成功",date:ago(120)};
  const payload = {accounts:[{entry_id:"a", platform:"pdd",untracked_orders:[
    ...Array(131).fill(order), {...order,title:"recent refund",date:ago(1)},
    ...Array(2).fill({kind:"pending_shipment",title:"waiting",status:"待发货",date:ago(60)})
  ]}],packages:[
    ...Array(543).fill({entry_id:"a",source:"pdd",canonical_status:"delivered",signed_time:ago(90)}),
    ...Array(44).fill({entry_id:"a",source:"pdd",canonical_status:"unknown",latest_event:"退款成功"}),
    ...Array(5).fill({entry_id:"a",canonical_status:"in_transit",latest_time:ago(30)}),
    ...Array(2).fill({entry_id:"a",canonical_status:"pending_shipment"}),
    {entry_id:"a",source:"pdd",title:"fresh",canonical_status:"delivered",signed_time:ago(1)}
  ]};
  overview._payload = full._payload = payload;
  overview.setConfig(cfg);
  const html = () => overview.shadowRoot.innerHTML;
  assert.equal(overview._statusCounts().all,7);
  assert.equal(overview._visiblePackages().length,5);
  assert.ok(html().includes("2 件 + 2 笔") && html().includes("waiting"));
  assert.doesNotMatch(html(),/data-key="order-a" open|笔订单未提供运单号|已完成 \d+ 件 · 展开/);
  assert.equal(overview._retainedOrders(payload.accounts[0]).untracked_orders.length,2);
  full.setConfig({display_mode:"full",completed_days:14});
  assert.equal(full._statusCounts().all,8);
  assert.equal(full._retainedOrders(payload.accounts[0]).untracked_orders.length,3);
  overview.setConfig({...cfg,show_completed:true,show_closed_orders:true,untracked_mode:"all"});
  assert.ok(html().includes("已完成 1 件 · 展开") && html().includes("recent refund"));
  assert.equal(payload.accounts[0].untracked_orders.length,134);
});

test("independent content switches and per-list batches do not alter counts", () => {
  const view = freshCard();
  view._payload = {accounts:[{entry_id:"a",platform:"pdd",warning:"synthetic warning",
    untracked_orders:Array(29).fill({title:"private order",status:"退款成功",kind:"order",date:ago(1)})},
    {entry_id:"b",platform:"jd"}],
    packages:Array.from({length:121},(_,i)=>({entry_id:"a",title:"private title",
      canonical_status:i ? "in_transit" : "out_for_delivery"}))};
  const cfg = {batch_size:20,order_batch_size:3,show_title:false,show_parcel_status:false,
    status_tabs:["in_transit"],show_status_counts:false,show_sync_time:false,show_account_selector:false,
    show_order_hint:false,warning_style:"hidden",show_tools:false,scroll_mode:"page"};
  view.setConfig(cfg);
  const html=()=>view.shadowRoot.innerHTML.split("</style>")[1];
  assert.doesNotMatch(html(),/private title|private order|synthetic warning|class="status-label"|class="account-select"|class="tools"|class="sync-label"|未计入包裹数量|data-status="out_for_delivery"/);
  assert.match(html(),/data-status="in_transit"/);
  assert.doesNotMatch(html().split("</nav>")[0],/<b>/);
  assert.equal(view._statusCounts().all,121);
  assert.equal((html().match(/<article /g)||[]).length,20);
  assert.equal((html().match(/class="order-item"/g)||[]).length,3);
  view._page++;
  view._orderPages.set("order-a-history",2);
  view._render(true);
  assert.equal((html().match(/<article /g)||[]).length,40);
  assert.equal((html().match(/class="order-item"/g)||[]).length,6);
  view._render();
  assert.equal(view._page,1);
  assert.equal(view._orderPages.size,0);
  view.setConfig({...cfg,display_mode:"overview",show_overview_footer:false,warning_style:"compact"});
  assert.doesNotMatch(html(),/class="overview-foot"|笔订单未提供运单号/);
  assert.match(html(),/class="sync-notices"/);
});

test("recipient signatures update the dialog without changing station arrivals", async () => {
  for (const [response, label] of [
    [{completion_status:"delivered", completion_time:"2026-12-12T12:00:00+08:00"}, "已签收"],
    [{pickup_confirmed:true}, "已取件"],
    [{completion_status:"delivered",timeline_source:"matched"}, "待取"],
    [{}, "待取"],
  ]) {
    const view = freshCard();
    view.setConfig({});
    view._activeAccount = "all";
    let removed = false;
    const status = {textContent:"待取"};
    const section = {innerHTML:"", querySelector:() => null};
    const fields = {
      ".timeline":section, ".status-label":status,
      ".latest-time":{},
      ".pickup":{remove() { removed = true; }},
    };
    const dialog = {open:true, querySelector:selector => fields[selector]};
    view._dialog = dialog;
    let reloaded = false;
    view._scheduleLoad = () => { reloaded = true; };
    view._hass = {callWS:async msg => {
      assert.equal(msg.type, "guotrace/timeline");
      return {state:"ready", timeline:[], ...response};
    }};
    await view._loadTimeline(dialog, {
      source:"taobao", canonical_status:"ready_for_pickup", entry_id:"a", parcel_id:"synthetic",
    });
    assert.equal(status.textContent, label);
    assert.equal(removed, label !== "待取");
    assert.equal(reloaded, removed);
    if (label === "已签收") assert.equal(fields[".latest-time"].dateTime,"2026-12-12T04:00:00.000Z");
  }
});

test("fixed_height is optional, per-card, and replaces only the inner height limit", () => {
  const view = freshCard(), sidebar = freshCard();
  const form = Card.getConfigForm();
  const field = form.schema.find(s=>s.name==="fixed_height");
  assert.equal(field.selector.number.unit_of_measurement,"px");
  assert.match(form.computeLabel(field),/整卡固定高度/);
  const html = () => view.shadowRoot.innerHTML.split("</style>")[1];
  for (const display_mode of ["overview","full","summary"]) {
    view.setConfig({display_mode, fixed_height:480, card_height:360, scroll_mode:"card"});
    assert.equal(view.getCardSize(),10);
    assert.match(html(),/class="guotrace [^"]*fixed-height/);
    assert.match(html(),/class="card-shell" tabindex="0" role="region"/);
    assert.doesNotMatch(html(),/scroll-card|scroll-auto/);
    assert.equal(view._config.card_height,360);
    assert.equal(sidebar._config.fixed_height,0);
  }
  view.setConfig({display_mode:"overview",fixed_height:0,card_height:360});
  assert.match(html(),/scroll-auto/);
  assert.doesNotMatch(html(),/fixed-height|包裹卡片滚动区域/);
  assert.equal(view.getCardSize(),11);
  view.setConfig({display_mode:"summary",fixed_height:"300"});
  assert.equal(view.getCardSize(),6);
  for (const fixed_height of [-10,"auto","bad; display:none",Infinity]) {
    view.setConfig({fixed_height});
    assert.equal(view._config.fixed_height,0);
  }
  view.setConfig({fixed_height:5000});
  assert.equal(view._config.fixed_height,2400);
});

test("automation IDs are account-specific and only available to admins on direct shipments", () => {
  const v = freshCard();
  const row = {parcel_id:"a".repeat(24),tracking_number:"PRIVATE",entry_id:"a"};
  assert.equal(v._automationId(row),"");
  v._hass={user:{is_admin:true}};
  assert.ok(v._automationId(row).includes("gt_" + row.parcel_id));
  assert.ok(!v._automationId(row).includes("PRIVATE"));
  assert.equal(v._automationId({...row,account_scope:"linked"}),"");
  assert.equal(v._automationId({...row,parcel_id:'"><img src=x>'}),"");
  assert.equal(v._automationId({...row,tracking_number:""}),"");
  assert.ok(!v._automationId({...row,linked_accounts:[{entry_id:"a"},{entry_id:"b"}]}).includes(row.parcel_id));
});



test("waiting without a returned ticket stays visible without inventing a code", () => {
  const view = freshCard();
  view.setConfig({});
  const waiting = {canonical_status:"ready_for_pickup"};
  assert.match(view._renderParcel(waiting), /暂未获取取件码/);
  assert.ok(!view._renderParcel({...waiting,canonical_status:"picked_up",pickup_code:"oldticket"}).includes("oldticket"));
  view.setConfig({show_pickup:false});
  assert.ok(!view._renderParcel(waiting).includes("暂未获取取件码"));
});


test("map ignores future place, reconciles route hints and trims passed stops",async ()=>{
  const fs=require("node:fs");
  const file=require.resolve("../custom_components/guotrace/frontend/guotrace-map.js");
  const {cityIndex,routeFor}=await import("data:text/javascript;base64,"+fs.readFileSync(file).toString("base64"));
  const {cities}=require("../custom_components/guotrace/frontend/guotrace-atlas.json");
  const find=cityIndex(cities);
  const route=p=>routeFor({canonical_status:"in_transit",...p},find,Date.parse);
  assert.equal(route({latest_event:"快件正在发往宁波市",latest_location:"宁波市"}).current,undefined);
  const r=route({timeline:[{text:"上海市已收寄",time:"2026-12-13"},{text:"分拨记录"},
    {text:"快递离开金华市，正在发往宁波市",time:"2026-12-14"}],
    route_cities:["上海"],predicted_cities:["上海","金华","宁波","福州"],destination_city:"宁波"});
  assert.equal(r.current.name,"金华");
  assert.deepEqual(r.plan.map(n=>n.name),["宁波"]);
  assert.equal(route({latest_event:"已到达宁波市",destination_city:"宁波",predicted_cities:["上海"]}).plan.length,0);
});

test("account recovery offers admins one direct link, never exposes it in hidden alerts", () => {
  const view = freshCard();
  view.setConfig({warning_style:"full"});
  const entries = [{entry_id:"demo",platform:"jd",unavailable:true,warning:"no data"}];
  const target = 'href="/config/integrations/integration/guotrace"';
  view._hass = {user:{is_admin:false}};
  assert.ok(!view._warnings(entries,entries).includes(target));
  view._hass.user.is_admin = true;
  assert.ok(view._warnings(entries,entries).includes(target));
  assert.ok(!view._warnings([{...entries[0],unavailable:false}],entries).includes(target));
  view.setConfig({warning_style:"hidden"});
  assert.equal(view._warnings(entries,entries),"");
});

async function offlineMap() {
  const file = require.resolve("../custom_components/guotrace/frontend/guotrace-map.js");
  return import("data:text/javascript;base64,"+require("node:fs").readFileSync(file).toString("base64"));
}

test("map always fits all observed cities and stops at national extent on narrow and wide screens",async()=>{
  const {fitView,boundView,zoomView,CHINA_VIEW:box}=await offlineMap();
  const {cities}=require("../custom_components/guotrace/frontend/guotrace-atlas.json");
  const nodes=Object.values(cities).map(([x,y])=>({x,y}));
  for(const [w,h] of [[282,260],[360,420],[860,480],[1600,300]]){
    const fit=boundView(fitView(w,h,nodes),w,h);
    for(const n of nodes) {
      assert.ok(Math.abs(n.x-fit.x)*fit.zoom<=w/2-fit.pad+.01);
      assert.ok(Math.abs(n.y-fit.y)*fit.zoom<=h/2-fit.pad+.01);
    }
    const national=zoomView(fit,.0001,w,h,0,0);
    assert.equal(national.zoom,fit.min);
    assert.equal(national.x,(box.left+box.right)/2);
    assert.equal(national.y,(box.top+box.bottom)/2);
    assert.deepEqual(zoomView(national,.5,w,h),national);
    const dragged=boundView({...national,x:99999,y:99999},w,h);
    assert.deepEqual(dragged,national);
    const edge=boundView({...national,x:99999,y:-99999,zoom:2},w,h);
    assert.ok(edge.x<=box.right && edge.y>=box.top);
  }
});

test("zoom holds the city under the cursor and individual fit centres the last scan",async()=>{
  const {fitView,zoomView}=await offlineMap();
  const current={x:11950,y:-3200};
  const v=fitView(800,440,[{x:11640,y:-3100},current,{x:12040,y:-3300}],current,64);
  assert.equal(v.x,current.x);
  assert.equal(v.y,current.y);
  const z=zoomView(v,1.25,800,440,568,183);
  assert.ok(Math.abs((z.x+168/z.zoom)-(v.x+168/v.zoom))<1e-6);
  assert.ok(Math.abs((z.y-37/z.zoom)-(v.y-37/v.zoom))<1e-6);
  assert.equal(zoomView(z,1000,800,440).zoom,10);
});

test("pixel clusters split as room becomes available and never displace a lone marker",async()=>{
  const {clusterPins}=await offlineMap();
  const points=Array.from({length:80},(_,i)=>({x:100+i%10*12,y:60+Math.floor(i/10)*15,node:{name:String(i)},rows:[i]}));
  for(const size of [28,40,64]){
    const groups=clusterPins(points,size);
    assert.ok(groups.length<points.length);
    assert.deepEqual(groups.flatMap(g=>g.rows).sort((a,b)=>a-b),points.map((_,i)=>i));
    for(const a of groups) for(const b of groups) if(a!==b)
      assert.ok(Math.abs(a.x-b.x)>=size+15 || Math.abs(a.y-b.y)>=size+15);
    const spread=points.map(p=>({...p,x:p.x*10,y:p.y*10}));
    const singles=clusterPins(spread,size);
    assert.equal(singles.length,spread.length);
    assert.ok(singles.every(g=>g.x===spread[g.rows[0]].x && g.y===spread[g.rows[0]].y));
  }
  assert.equal(clusterPins([{...points[0],rows:[1,2]}],40)[0].rows.length,2);
});

test("map keeps a scanned transfer stop between provider anchors and ignores predicted stops already passed",async()=>{
  const {routeFor,cityIndex}=await offlineMap();
  const find=cityIndex(require("../custom_components/guotrace/frontend/guotrace-atlas.json").cities);
  const r=routeFor({canonical_status:"in_transit",origin_city:"福州",route_cities:["金华","福州"],
    predicted_cities:["福州","温州","宁波"],destination_city:"宁波",
    timeline:["福州","温州","金华"].map((location,i)=>({location,time:"2026-12-0"+(i+1)}))},find,Date.parse);
  assert.deepEqual(r.points.map(x=>x.name),["福州","温州","金华"]);
  assert.deepEqual(r.plan.map(x=>x.name),["宁波"]);
});

test("dialogs get their own opaque base while the card keeps following the HA theme",()=>{
  const view=freshCard(), props=new Map();
  view.style={setProperty:(k,v)=>props.set(k,v),removeProperty:k=>props.delete(k)};
  view.setConfig({theme_preset:"auto",theme_mode:"auto"});
  for(const darkMode of [false,true,false]){
    view._hass={themes:{darkMode}};
    Card.prototype._applyVisualConfig.call(view);
    assert.equal(props.get("--gt-dialog-base"),darkMode?"#1c1c1e":"#fff");
    assert.equal(props.has("--gt-surface"),false);
    assert.equal(props.has("--ha-card-background"),false);
    assert.equal(props.has("--card-background-color"),false);
  }
});

test("themes track HA appearance and clear custom values when returning to automatic mode",()=>{
  const view = freshCard(), props = new Map();
  view.style={setProperty:(key,val)=>props.set(key,val),removeProperty:key=>props.delete(key)};
  const apply=Card.prototype._applyVisualConfig.bind(view);
  const old=window.CSS;
  window.CSS={supports:(_,v)=>!!v};
  try {
    for(const theme_preset of ["ocean","meadow","apricot","iris"]){
      view.setConfig({theme_preset});
      view._hass={themes:{darkMode:false}};
      apply();
      const light=[props.get("--gt-surface"),view._mapTheme.palette[1]];
      view._hass={themes:{darkMode:true}};
      apply();
      assert.notEqual(props.get("--gt-surface"),light[0]);
      assert.notEqual(view._mapTheme.palette[1],light[1]);
    }
    view.setConfig({theme_preset:"custom",theme_mode:"light",route_color:[25,60,100],map_land_color:"#f0ffee"});
    apply();
    assert.equal(view._mapTheme.route,"rgb(25,60,100)");
    assert.equal(view._mapTheme.palette[1],"#f0ffee");
    assert.equal(props.get("--gt-color-scheme"),"light");
    view.setConfig({theme_preset:"invalid"});
    apply();
    assert.equal(view._config.theme_preset,"auto");
    assert.equal(props.has("--primary-text-color"),false);
    assert.equal(props.has("--gt-surface"),false);
  } finally {window.CSS=old;}
});

test("same-city thumbnails stay separate on a phone, near the border and at full zoom", async()=>{
  const {fanSlots,fitView,zoomView}=await offlineMap();
  for(const [width,height,size] of [[282,210,40],[350,350,40],[760,400,64],[1200,530,48]]){
    const max=zoomView(fitView(width,height,[{x:12100,y:-3250}]),100,width,height);
    assert.equal(max.zoom,10);
    for(const [x,y] of [[width/2,height/2],[width/2,38],[18,12],[width-18,height/2]]){
      const occupied=[[width-54,height-124,width,height]];
      const slots=fanSlots(x,y,3,size,width,height,occupied);
      assert.equal(slots.length,3);
      slots.forEach((a,i)=>{
        assert.ok(a.x>=size/2 && a.x<=width-size/2 && a.y>=size/2 && a.y<=height-size/2);
        assert.ok(Math.hypot(a.x-x,a.y-y)>size/2);
        assert.ok(a.x+size/2<width-54 || a.y+size/2<height-124);
        for(const b of slots.slice(i+1))assert.ok(Math.max(Math.abs(a.x-b.x),Math.abs(a.y-b.y))>=size);
      });
    }
    assert.equal(fanSlots(width/2,height/2,50,size,width,height).length<=8,true);
  }
});

test("map items have no overlaid detail trigger and the logistics action stays distinct",()=>{
  const view=freshCard();
  const parcel={parcel_id:"mock",canonical_status:"in_transit",title:"item"};
  view.setConfig({display_mode:"map"});
  const markup=view._renderParcel(parcel);
  assert.doesNotMatch(markup,/class="parcel-open"/);
  assert.match(markup,/class="timeline-open" aria-haspopup="dialog"/);
  assert.match(markup,/class="gt-locate"/);
  view.setConfig({display_mode:"full"});
  assert.match(view._renderParcel(parcel),/class="parcel-open" aria-haspopup="dialog"/);
  view.setConfig({display_mode:"map",show_timeline:false,show_details:false});
  assert.doesNotMatch(view._renderParcel(parcel),/timeline-open|parcel-open/);
});


test("paired PDD pickup explains a logistics-only result without treating a status as a ticket", () => {
  const c = freshCard();
  c.setConfig({show_pickup:true});
  const p = {source:"pdd", entry_id:"a", canonical_status:"ready_for_pickup", timeline_source:"cainiao",
    code:"ACCEPT", pickup_code:"", latest_event:"已到驿站，请凭取货码领取"};
  for (const html of [c._renderParcel(p), c._pickupSheet([p])]) {
    assert.match(html, /菜鸟仅补充物流/);
    assert.doesNotMatch(html, /ACCEPT|copy-pickup/);
  }
  for (const html of [c._renderParcel({...p, pickup_code:"A-123"}), c._pickupSheet([{...p,pickup_code:"A-123"}])]) {
    assert.match(html, /A-123/);
    assert.doesNotMatch(html, /菜鸟仅补充物流/);
  }
  assert.doesNotMatch(c._renderParcel({...p, source:"cainiao"}), /菜鸟仅补充物流/);
  c.setConfig({show_pickup:false});
  assert.doesNotMatch(c._renderParcel(p), /菜鸟仅补充物流/);
});


test("PDD opens an order even with a cached relay timeline and replaces its attribution", async () => {
  const view = freshCard();
  view.setConfig({});
  view._activeAccount = "all";
  const p = {entry_id:"a", parcel_id:"test", source:"pdd", canonical_status:"ready_for_pickup",
    timeline_source:"cainiao",timeline:[{text:"old scan"},{text:"other scan"}]};
  view._payload = {packages:[p]};
  const section = {innerHTML:"", querySelector:() => null};
  const tip = {textContent:""};
  const dialog = {open:true,querySelector:s => ({".timeline":section, ".pickup small":tip})[s]};
  view._dialog = dialog;
  let reads=0, refreshes=0;
  view._reloadSnapshot=()=>{refreshes++;};
  view._hass = {callWS:async msg => {
    reads++;
    assert.equal(msg.type,"guotrace/timeline");
    return {state:"ready",timeline_source:"pdd",pickup_available:true,station_arrival:true,
            timeline:[{text:"current scan"}]};
  }};
  await view._loadTimeline(dialog,p);
  assert.equal(reads,1);
  assert.equal(refreshes,1);
  assert.match(tip.textContent,/已获取取件码/);
  assert.match(section.innerHTML,/current scan/);
  assert.doesNotMatch(section.innerHTML,/菜鸟补查|old scan|other scan/);
});

test("local SMS prefill rejects ambiguity and never submits messages", () => {
  const view=freshCard();
  const parse=s=>view._parsePickupMessage(s);
  assert.deepEqual(parse("ZT001233445566 已到东门驿站，取件码：３－２－０９８"),
    {station:"东门驿站",tracking:"ZT001233445566",ticket:"3-2-098"});
  for (const msg of ["验证码123456","取件码 123，验证码 456","已取件，取件码 8899",
      "取件码 123 取件码 234","取货码 123****","取件码 12345678901","取件码 SF1234567890",
      "取件码 123 已失效","取件码 33","1234567890123"])
    assert.equal(parse(msg),null);
});

test("tools follow account filters and keep private data off the summary", () => {
  const c=freshCard();
  c.setConfig({display_mode:"full",show_pickup:true,show_timeline:true});
  c._hass={user:{id:"test",is_admin:true}};
  const p={entry_id:"a",source:"pdd",canonical_status:"ready_for_pickup",pickup_code:"Z-22",
      parcel_id:"p",pickup_station:"东门快递柜",pickup_source:"pdd_assistant",
      timeline:[{text:"快递已放入东门快递柜",time:ago(1)},{text:"快递已到东门快递柜",time:ago(2)}]};
  c._payload={organizer:true,station_aliases:[{keyword:"东门",label:"<test>"}],
    accounts:[{entry_id:"a",account_name:"Demo",platform:"pdd"}],packages:[p]};
  c._activeAccount="a";
  assert.match(c._managementBar([p]),/取件工具/);
  const stats=c._toolsStats();
  assert.match(stats,/1 件有明确入站记录/);
  assert.match(stats,/&lt;test&gt;/);
  assert.doesNotMatch(stats,/<test>|Z-22/);
  assert.match(c._pickupSheet([p]),/快递助手/);
  assert.match(c._renderParcel({...p,canonical_status:"picked_up",manual_collection_at:ago(1),pickup_code:""}),/手动已取/);
  c.setConfig({display_mode:"full",show_tools:false,show_pickup:false});
  assert.doesNotMatch(c._managementBar([p]),/取件工具/);
  assert.doesNotMatch(c._toolsStats(),/东门|取件码|到站时段/);
  c.setConfig({display_mode:"summary"});
  assert.equal(c._managementBar([p]),"");
});


test("login management shows recovery guidance without putting account data in external URLs",()=>{
  const view = freshCard();
  view.setConfig({display_mode:'full',show_account:true,warning_style:'full'});
  const a = {entry_id:"e1",account_name:"<test>",login:{state:'auth',standby:true,kind:"desktop"},
    platform:"jd",unavailable:true,reauth:true,warning:"<b>expired</b>"};
  const b = {entry_id:"e2",platform:"pdd",login:{state:"success"}};
  view._payload = {packages:[],accounts:[a,b]};
  view._hass={user:{is_admin:true}};
  const html=view._loginPanel('e1');
  assert.match(html,/已配置备用/);
  assert.match(html,/config_entry=e1/);
  assert.match(html,/https:\/\/trade\.m\.jd\.com/);
  assert.doesNotMatch(html,/<test>|<b>expired|config_entry=e2|e1\?/);
  assert.match(view._loginPanel('all'),/拼多多订单/);
  assert.match(view._warnings([a],[a,b]),/查看登录方式/);
  view._hass.user.is_admin=false;
  assert.equal(view._loginPanel('all'),"");
  assert.doesNotMatch(view._warnings([a],[a,b]),/查看登录方式/);
  view._hass.user.is_admin=true;
  view.setConfig({display_mode:"summary"});
  assert.equal(view._loginPanel('all'),"");
});


test("JD optional list source is visible without leaking pasted request fields",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full"});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  const login={kind:"desktop",state:"partial",order_state:"hk_incomplete",
    read_source:"hk_desktop",hk_list:true,jd_hk_request:"private",jd_hk_cookie:"secret"};
  const report=c._feedbackLog({platform:"jd",login});
  assert.match(report,/hk_incomplete/);
  assert.match(report,/hk_desktop/);
  assert.doesNotMatch(report,/private|secret/);
  for (const state of ["hk_list_login","hk_detail_login","hk_detail_redirect","hk_no_waybill"]) {
    const logged=c._feedbackLog({platform:"jd",login:{...login,state:"auth",order_state:state}});
    assert.ok(logged.includes(state));
    assert.doesNotMatch(logged,/private|secret/);
  }
});

test("optional feedback is an allowlist for one account without raw strings or counts by default",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full"});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  const sample={entry_id:"private-id",platform:"jd",account_name:"private-name",
    warning:"private URL",login:{version:"0.11.2",state:"partial",kind:"mobile",order_state:"international_redirect"},
    sync_log:Array(18).fill({outcome:"partial",at:"private-time",total:137,tickets:52,duration_ms:200,interval:15,
      message:"private-log",pickup_code:"private-code"})};
  const text=c._feedbackLog(sample);
  assert.match(text,/2026.2.3/);
  assert.match(text,/international_redirect/);
  assert.equal(text.match(/200 \/ 15/g).length,16);
  assert.doesNotMatch(text,/private|137|52|件数/);
  assert.match(c._feedbackLog(sample,true),/137 \/ 52/);
  assert.doesNotMatch(c._feedbackLog(sample),/137|52/);
  c._hass.config.version="private-version";
  const bad={platform:"private",login:{state:"private",version:"private",order_state:"private"},
    sync_log:[{outcome:"private",duration_ms:"private",total:"private",interval:-5,tickets:11111111111}]};
  assert.doesNotMatch(c._feedbackLog(bad,true),/private|111111|-5/);
  c._payload={accounts:[sample,{entry_id:"other",platform:"pdd",account_name:"other-name"}],packages:[]};
  c._activeAccount=sample.entry_id;
  assert.match(c._syncPanel(),/预览反馈日志/);
  assert.doesNotMatch(c._syncPanel(),/other-name/);
  c._hass.user.is_admin=false;
  assert.equal(c._feedbackLog(sample),"");
  assert.equal(c._syncPanel(),"");
  c._hass.user.is_admin=true;
  c.setConfig({display_mode:"summary"});
  assert.equal(c._syncPanel(),"");
  assert.equal(c._feedbackLog(sample),"");
});

test("PDD account health and single-account feedback separate current sync from history",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_tools:true});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  const a={platform:"pdd",entry_id:"e",account_name:"private-name",warning:"private-message",
    login:{state:"success"},pdd_recent_state:"success",partial:true,
    sync_log:[{outcome:"success",duration_ms:76,interval:15,total:137,tickets:52}],
    order_summary:{visible:193,history_pages:17,without_tracking:74}};
  c._payload={accounts:[a],packages:[]};
  c._activeAccount="all";
  for(const [state,label] of [
    ["running","读取中"],["complete","已读完"],["retry","中断，待重试"],
    ["unsupported","当前 HA 环境不支持翻页（需 Chromium）"],["verify","需核对官网登录"],["skipped","未读取"]
  ]){
    a.pdd_history_state=state;
    const line="近期同步：成功 · 历史订单："+label;
    assert.ok(c._tools([a]).includes(line));
    assert.ok(c._syncPanel().includes(line));
    for(const counts of [false,true]){
      const report=c._feedbackLog(a,counts);
      assert.equal(report.split("\n").filter(x=>x===line).length,1);
      assert.doesNotMatch(report,/private|193|17 页|74 笔/);
      assert.equal(report.includes("137 / 52"),counts);
    }
  }
  const update=overrides=>c._feedbackLog({...a,...overrides});
  assert.match(update({pdd_recent_state:"station_only"}),/近期同步：仅查驿站 · 历史订单：未读取/);
  assert.match(update({pdd_recent_state:"partial"}),/近期同步：部分成功/);
  assert.match(update({stale:true,pdd_history_state:"complete"}),/近期同步：同步失败，保留上次结果 · 历史订单：状态未知/);
  assert.match(update({reauth:true}),/需重新登录 · 历史订单：状态未知/);
  assert.match(update({unavailable:true}),/等待首次同步 · 历史订单：状态未知/);
  assert.doesNotMatch(update({platform:"jd"}),/近期同步|历史订单/);
  const bad={...a,pdd_recent_state:"<script>private",pdd_history_state:"constructor"};
  assert.match(c._feedbackLog(bad),/近期同步：状态未知 · 历史订单：状态未知/);
  assert.doesNotMatch(c._tools([bad]),/script|constructor/);
  delete a.pdd_recent_state;
  delete a.pdd_history_state;
  assert.match(c._feedbackLog(a),/近期同步：状态未知 · 历史订单：状态未知/);
  a.order_summary.history_loading=1;
  assert.match(c._feedbackLog(a),/历史订单：读取中/);
  a.order_summary={history_complete:1};
  assert.match(c._feedbackLog(a),/历史订单：已读完/);
});

test("feedback only toggles the preview and offers manual copy on insecure connections",async()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full"});
  c._hass={user:{is_admin:true}};
  let selected=false,pressed="false";
  const text={defaultValue:"safe",value:"safe",dataset:{withCounts:"with totals"},focus(){},select(){selected=true;}};
  const tip={};
  const box={querySelector:q=>q==="textarea"?text:tip};
  const button={closest:()=>box,dataset:{report:"counts"},getAttribute:()=>pressed,setAttribute:(_,v)=>{pressed=v;}};
  await c._feedbackAction(button);
  assert.equal(text.value,"with totals");
  await c._feedbackAction(button);
  assert.equal(text.value,"safe");
  button.dataset.report="copy";
  await c._feedbackAction(button);
  assert.ok(selected);
  assert.match(tip.textContent,/手动复制/);
});


test("private waybills work without a pickup code and require explicit carrier confirmation",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_tools:true,show_timeline:true});
  c._hass={user:{id:"a",is_admin:true}};
  c._payload={organizer:true,accounts:[],packages:[]};
  const state={items:[{key:"demo",label:"<sample>",ticket:"",station:"",tracking:"001234567890",done:false}],
    courier:{provider:"kuaidi100",carriers:{zhongtong:"中通快递"}}};
  const html=c._personalPanel(state,null);
  assert.match(html,/未填取件码/);
  assert.match(html,/确认查询/);
  assert.match(html,/消耗查询额度/);
  assert.match(html,/&lt;sample&gt;/);
  assert.doesNotMatch(html,/001234567890|copy-pickup|<sample>/);
  assert.match(c._personalPanel(state,state.items[0]),/001234567890/);
  assert.match(c._managementBar([]),/我的运单/);
  c._hass.user.is_admin=false;
  assert.doesNotMatch(c._personalPanel(state,null),/确认查询/);
  c._hass.user.is_admin=true;
  state.items[0].done=true;
  assert.doesNotMatch(c._personalPanel(state,null),/确认查询/);
  c.setConfig({display_mode:"summary"});
  assert.doesNotMatch(c._managementBar([]),/我的运单/);
});

test("temporary Cainiao token refresh has its own safe account and feedback state",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_account:true});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  for(const platform of ["cainiao","taobao"]){
    const a={entry_id:"e",platform,stale:true,login:{state:"token_refresh"},
      sync_log:[{outcome:"token_refresh",duration_ms:15,interval:15}]};
    c._payload={accounts:[a],packages:[]};
    assert.match(c._loginPanel("e"),/令牌更新待重试/);
    assert.match(c._loginPanel("e"),/等待下次自动同步/);
    assert.doesNotMatch(c._loginPanel("e"),/定位原账号 → 重新认证/);
    assert.match(c._tools([a]),/令牌更新待重试/);
    assert.equal(c._feedbackLog(a).match(/token_refresh/g)?.length,2);
  }
});

test("personal waybills honor card visibility, including leading zeros and a dialog override",()=>{
  const c=freshCard();
  c._hass={user:{id:"a",is_admin:false}};
  const state={items:[{key:"demo",tracking:"001234567890",done:false},
    {key:"old",tracking:"TEST00000001",done:true},{key:"ticket",ticket:"A-23",tracking:""}]};
  c.setConfig({display_mode:"full",show_tracking_number:true});
  const full=c._personalPanel(state,null);
  assert.match(full,/001234567890/);
  assert.match(full,/TEST00000001/);
  assert.equal(full.match(/data-op="copy-number"/g)?.length,2);
  assert.equal(full.match(/data-op="open-tracker"/g)?.length,2);
  assert.doesNotMatch(full,/href=|确认查询/);
  const masked=c._personalPanel(state,null,false);
  assert.doesNotMatch(masked,/001234567890|TEST00000001/);
  assert.match(masked,/001••••7890/);
  c.setConfig({display_mode:"full"});
  assert.doesNotMatch(c._personalPanel(state,null),/001234567890|TEST00000001/);
  assert.match(c._personalPanel(state,null,true),/001234567890/);
  c.setConfig({display_mode:"full",show_tracking:false,show_tracking_number:true});
  assert.doesNotMatch(c._personalPanel(state,null,true),/001234567890|••••|copy-number|open-tracker|toggle-numbers/);
});

test("personal lookup uses a fixed destination only after consent, with no referrer",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full"});
  const oldDocument=global.document, oldConfirm=window.confirm;
  let approved=false, prompts=0, visits=[];
  try {
    window.confirm=text=>{prompts++;assert.match(text,/17TRACK/);assert.doesNotMatch(text,/001234567890/);return approved;};
    global.document={createElement:tag=>{
      assert.equal(tag,"a");
      return {click(){visits.push([this.href,this.target,this.rel]);}};
    }};
    for(const value of ["", "12345678&other=1","javascript:12345678","A0000000#fragment","NOLETTERS", "a".repeat(49)+"1"]){
      c._openPersonalTracker(value);
    }
    assert.equal(prompts,0);
    c._openPersonalTracker("001234567890");
    assert.equal(prompts,1);
    assert.equal(visits.length,0);
    approved=true;
    c._openPersonalTracker("001234567890");
    assert.deepEqual(visits,[["https://t.17track.net/zh-cn?nums=001234567890&fc=0","_blank","noopener noreferrer"]]);
    c.setConfig({display_mode:"full",show_tracking:false});
    c._openPersonalTracker("TEST12345678");
    assert.equal(visits.length,1);
  } finally {global.document=oldDocument;window.confirm=oldConfirm;}
});

test("environment-only warnings move into account status while data limitations remain visible",()=>{
  const c=freshCard();
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  const pdd={platform:"pdd",entry_id:"p",partial:true,pdd_recent_state:"success",pdd_history_state:"unsupported",
    warning:"当前 HA 环境无法使用 Chromium 翻页，拼多多仍可读取近期订单。"};
  const jd={platform:"jd",entry_id:"j",partial:true,login:{state:"partial",order_state:"renderer_unavailable"},
    warning:"京东订单页需动态加载，当前 HA 环境缺少可用的 Chromium 或 Python 渲染环境，数量未知。"};
  const all=[pdd,jd];
  c._payload={accounts:all,packages:[]};
  c.setConfig({display_mode:"full",show_tools:true});
  assert.equal(c._warnings(all,all),"");
  assert.match(c._tools(all),/账号状态 · 京东数量未知/);
  assert.match(c._tools(all),/近期同步：成功/);
  assert.match(c._tools(all),/京东订单页需动态加载/);
  assert.doesNotMatch(c._tools(all),/个正常|个需关注/);
  assert.match(c._refreshFeedback(all),/京东数量未知/);
  c._activeAccount="p";
  assert.match(c._tools(all),/账号状态 · 仅近期/);
  assert.doesNotMatch(c._tools(all),/京东/);
  c._activeAccount="all";
  c.setConfig({display_mode:"full",show_tools:false});
  assert.match(c._warnings(all,all),/<summary>京东数量未知 · 拼多多仅近期<\/summary>/);
  c.setConfig({display_mode:"overview"});
  assert.match(c._warnings(all,all),/<summary>京东数量未知 · 拼多多仅近期<\/summary>/);
  c.setConfig({display_mode:"full",warning_style:"full"});
  assert.match(c._warnings(all,all),/Chromium/);
  c.setConfig({display_mode:"full",warning_style:"compact"});
  assert.match(c._warnings(all,all),/2 个账号需核对/);
  c.setConfig({display_mode:"overview",warning_style:"hide_chromium"});
  assert.equal(c._warnings(all,all),"");
  assert.equal(c._warnings([{...jd,login:undefined,warning:"香港站需要可用的 Chromium 渲染环境。"}],all),"");
  const real={platform:"cainiao",entry_id:"c",warning:"需要重新登录",reauth:true};
  assert.match(c._warnings([...all,real],[...all,real]),/需要重新登录/);
  assert.doesNotMatch(c._warnings([...all,real],[...all,real]),/Chromium/);
  for(const warning of [{...pdd,pdd_recent_state:"partial"},{...pdd,pdd_history_state:"verify"},
    {...pdd,warning:pdd.warning+" 同步数量变化较大"},{...jd,reauth:true},{...jd,stale:true},
    {...jd,unavailable:true},{...jd,login:{state:"verify"}},{...jd,login:{state:"limited"}},
    {...jd,warning:"Chromium 以外的错误"},{...jd,login:{order_state:"international_redirect"}}]){
    assert.notEqual(c._warnings([warning],all),"");
  }
  c.setConfig({display_mode:"full",warning_style:"hide_chromium"});
  c._activeAccount="j";
  c._render();
  assert.match(c.shadowRoot.innerHTML,/<b>—<\/b>/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/暂无待收包裹/);
  assert.deepEqual(c._payload.accounts,all);
});

test("PDD verification and login expiry show different recovery actions",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_account:true});
  c._hass={user:{is_admin:true}};
  const a={entry_id:"e",platform:"pdd",login:{state:"verify"}};
  c._payload={accounts:[a],packages:[]};
  assert.match(c._loginPanel("e"),/不要反复导入/);
  a.login.state="auth";
  assert.match(c._loginPanel("e"),/定位原账号 → 重新认证/);
  assert.match(c._loginPanel("e"),/orders\.html/);
});

test("verification and throttling prioritize official checks without repeated imports",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_account:true});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  for (const platform of ["cainiao","taobao"]) {
    const a={entry_id:"e",platform,login:{state:"verify"}};
    c._payload={accounts:[a],packages:[]};
    assert.match(c._loginPanel("e"),/不要反复导入/);
    assert.doesNotMatch(c._loginPanel("e"),/定位原账号 → 重新认证/);
    a.login={state:"success",extra_pause:"limited",history:{minutes:0,
      events:[{stage:"supplement",outcome:"limited",ago:0,count:1}]}};
    const panel=c._loginPanel("e");
    assert.match(panel,/为拼多多补查/);
    assert.match(panel,/已暂缓该账号/);
    assert.match(panel,/平台解除限流/);
    assert.match(c._feedbackLog(a),/supplement \/ limited/);
    a.login={state:"success",extra_pause:"<private>"};
    assert.doesNotMatch(c._loginPanel("e"),/已暂缓该账号|private/);
  }
});

test("JD login history distinguishes signed out and identity mismatch without claiming expiry",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full"});
  c._hass={user:{is_admin:true}};
  const history={minutes:1440, jd_login_after_config:1440,
    totals:{jd_login_required:1,jd_account_mismatch:1},last:{jd_login_required:0,jd_account_mismatch:10},
    events:[{stage:"sync",outcome:"jd_login_required",ago:0,count:1},
      {stage:"sync",outcome:"jd_account_mismatch",ago:10,count:1}]};
  const a={platform:"jd",entry_id:"e",login:{state:"auth",history}};
  const panel=c._loginHistoryPanel(a);
  assert.match(panel,/京东要求登录/);
  assert.match(panel,/京东账号不一致/);
  assert.match(panel,/1440 分钟/);
  assert.doesNotMatch(panel,/会话过期/);
  const log=c._feedbackLog(a);
  assert.match(log,/jd_login_required \/ 1/);
  assert.match(log,/jd_account_mismatch \/ 1/);
  assert.match(log,/重新配置到京东要求登录 1440 分钟/);
  history.events.reverse();
  assert.match(c._loginHistoryPanel(a),/必须属于同一京东账号/);
  history.events.reverse();
  c._payload={accounts:[a],packages:[]};
  for(const state of ["verify","limited"]){
    a.login.state=state;
    assert.match(c._loginPanel("e"),/反复导入/);
    assert.doesNotMatch(c._loginPanel("e"),/定位原账号 → 重新认证/);
  }
  for(const bad of [-5,"private",1441]){
    history.jd_login_after_config=bad;
    assert.doesNotMatch(c._feedbackLog(a)+c._loginHistoryPanel(a),/重新配置到京东要求登录|private|1441/);
  }
  c._hass.user.is_admin=false;
  assert.equal(c._loginHistoryPanel(a)+c._feedbackLog(a),"");
});

test("admin login history exports bounded categories and elapsed time only",()=>{
  const c=freshCard();
  c.setConfig({display_mode:"full",show_account:true});
  c._hass={user:{is_admin:true},config:{version:"2026.2.3"}};
  const history={minutes:1440,totals:{success:2,private:15,auth:99999},last:{success:0,auth:0},
    recovered:1,last_recovery:15,expiry_after_config:1440,persistent:false,
    events:[{stage:"sync",outcome:"success",ago:0,count:2,raw:"private"},
      {stage:"page",outcome:"token_refresh",ago:15,count:1},
      {stage:"private",outcome:"auth",ago:3,count:1},{stage:"list",outcome:"constructor",ago:0,count:1},
      {stage:"list",outcome:"verify",ago:99999,count:1}]};
  const a={platform:"taobao",entry_id:"e",login:{state:"success",history}};
  c._payload={accounts:[a],packages:[]};
  for(const panel of [c._loginPanel("e"),c._syncPanel()]){
    assert.match(panel,/登录记录 · 最近 7 天/);
    assert.match(panel,/最近一次间隔约 15 分钟/);
    assert.match(panel,/本次仅在内存记录/);
    assert.doesNotMatch(panel,/private|99999|constructor/);
  }
  const log=c._feedbackLog(a);
  assert.match(log,/15 \/ page \/ token_refresh \/ 1/);
  assert.match(log,/重新配置到报告过期 1440 分钟/);
  assert.doesNotMatch(log,/private|99999|constructor|verify/);
  c._hass.user.is_admin=false;
  assert.equal(c._loginHistoryPanel(a)+c._feedbackLog(a),"");
  c._hass.user.is_admin=true;
  c.setConfig({display_mode:"summary"});
  assert.equal(c._loginHistoryPanel(a)+c._feedbackLog(a),"");
});
