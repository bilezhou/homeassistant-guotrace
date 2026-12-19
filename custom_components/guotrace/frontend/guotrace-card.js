/*
 * GuoTrace dashboard card
 *
 * Copyright (C) 2026 GuoTrace contributors
 * SPDX-License-Identifier: GPL-3.0-only
 *
 * This project is a derivative work inspired by O96u/ParcelHelper.
 * It is not affiliated with Cainiao, Taobao, or Home Assistant.
 */

const CARD_TAG = "guotrace-card";
const CARD_VERSION = "0.11.15";
const WS_TYPE = "guotrace/packages";
const PARCEL_PLACEHOLDER = "📦";
const DEFAULT_ACCENT = "#1689f5";

const COURIER_APIS = Object.freeze({kuaidi100:"快递100", kdniao:"快递鸟 1002", kdniao_8001:"快递鸟 8001"});
const PLATFORM_NAMES = Object.freeze({
  cainiao: "菜鸟",
  taobao: "淘宝",
  jd: "京东",
  pdd: "拼多多",
  fengchao: "丰巢",
  xiaomi: "小米",
});

const STATUS_META = Object.freeze({
  all: { label: "全部", icon: "◎", order: 0 },
  ready_for_pickup: { label: "待取", icon: "▣", order: 1 },
  exception: { label: "异常", icon: "!", order: 2 },
  out_for_delivery: { label: "派送中", icon: "➜", order: 3 },
  in_transit: { label: "运输中", icon: "↝", order: 4 },
  pending_shipment: { label: "待发货", icon: "◷", order: 5 },
  unknown: { label: "其他", icon: "?", order: 6 },
  delivered: { label: "已完成", icon: "✓", order: 7 },
});

// Each preset has matching day/night inks, surfaces and physical map colours.
const PRESETS = {
  ocean: [
    ["#0066b8","#edf6ff","#ffffff","#112e4d","#536c84","#b7dcf4","#e8f2f1","#008470"],
    ["#77c5ff","#0d1c30","#152b43","#e7f4ff","#a8c1d6","#102a47","#204460","#4fd6bc"],
  ],
  meadow: [
    ["#006e5a","#edf6f0","#fcfffc","#17392d","#526c62","#b5dedb","#e3efdd","#986007"],
    ["#6fe3be","#102421","#183530","#ecfaf5","#abc9be","#0f3038","#234d40","#ffcb75"],
  ],
  apricot: [
    ["#a74618","#fbf2e9","#fffcf8","#452b23","#765b51","#cddde0","#f5e6cc","#007b78"],
    ["#ffb17e","#291d1b","#3b2925","#fff1e2","#dac1b2","#253544","#503832","#76d7ca"],
  ],
  iris: [
    ["#6346b6","#f4f1fe","#fefcff","#2e2548","#675d80","#ccd7f7","#ede6f6","#087e85"],
    ["#c7b1ff","#1c192d","#2b2640","#f4eefe","#c2b9da","#1b2649","#393358","#58d8d3"],
  ],
};

function cardTheme(cfg,dark) {
  const preset=Object.hasOwn(PRESETS,cfg.theme_preset) ? PRESETS[cfg.theme_preset][Number(dark)] : null;
  const custom=cfg.theme_preset==="custom";
  const fixed=custom || cfg.theme_mode!=="auto";
  const [accent,base,tile,ink,muted,water,land,plan] = preset || (dark
    ? ["#72bfff","#161d26","#212b38","#edf4fb","#a4b5c6","#122738","#223746","#4ad6b5"]
    : ["#096bc2","#f8fafc","#ffffff","#17324f","#556c82","#c7e2fa","#f0f4f7","#087c6b"]);
  const read=(name,fallback)=>preset?fallback:cssColor(cfg[name],fallback);
  const text=read("text_color",preset||fixed?ink:"");
  const secondary=read("muted_color",preset||fixed?muted:"");
  const bg=read("card_background",preset||fixed?base:"");
  const item=read("item_background",preset||fixed?tile:"");
  const brand=read("accent_color",preset||fixed?accent:DEFAULT_ACCENT);
  const sea=read("map_water_color",water);
  const ground=read("map_land_color",land);
  return {accent:brand,base:bg,tile:item,ink:text,muted:secondary,
    map:{accent:brand,route:read("route_color",""),planned:read("planned_color",plan),
      palette:[sea,ground,sea,dark?"#45738d":"#96bdd4",secondary||muted,text||ink,item||tile]}};
}

const DEFAULT_CONFIG = Object.freeze({
  title: "裹迹",
  entry_ids: [],
  statuses: [],
  group_by: "status",
  sort_by: "updated",
  max_items: 0,
  completed_days: 0,
  density: "comfortable",
  display_mode: "auto",
  show_map: true,
  map_width: 62,
  map_height: 620,
  map_columns: 0,
  map_image_size: 40,
  show_details: true,
  show_notes: true,
  layout: "auto",
  columns: 0,
  min_item_width: 320,
  max_item_width: 680,
  content_max_width: 1600,
  image_position: "auto",
  image_fit: "cover",
  title_lines: 2,
  event_lines: 3,
  status_filter_style: "scroll",
  initial_status: "all",
  show_header: true,
  show_sync_time: true,
  show_account_selector: true,
  show_tools: true,
  show_status_counts: true,
  show_order_hint: true,
  show_title: true,
  show_parcel_status: true,
  show_overview_footer: true,
  show_limit_note: true,
  show_closed_orders: true,
  expand_pending_orders: true,
  warning_style: "auto",
  untracked_mode: "auto",
  scroll_mode: "auto",
  batch_size: 40,
  order_batch_size: 5,
  status_tabs: [],
  show_logo: true,
  show_status_filter: true,
  show_refresh: true,
  show_images: true,
  show_timeline: true,
  show_account: true,
  account_selector: "auto",
  show_platform: true,
  show_carrier: true,
  show_tracking: true,
  show_tracking_number: false,
  show_latest_time: true,
  show_eta: true,
  show_event: true,
  show_location: true,
  show_pickup: true,
  show_pickup_list: true,
  show_group_heading: true,
  show_completed: true,
  show_untracked_orders: true,
  theme_preset: "auto",
  theme_mode: "auto",
  accent_color: "",
  card_background: "",
  item_background: "",
  image_size: 76,
  font_scale: 1,
  border_radius: 16,
  card_padding: 14,
  item_gap: 10,
  card_height: 0,
  fixed_height: 0,
  empty_text: "暂时没有符合条件的包裹",
});

function asArray(value) {
  if (Array.isArray(value)) return value;
  if (typeof value === "string" && value.trim()) {
    return value.split(",").map((item) => item.trim()).filter(Boolean);
  }
  return [];
}

function boolValue(value, fallback) {
  return typeof value === "boolean" ? value : fallback;
}

function clampNumber(value, fallback, min, max) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(max, Math.max(min, parsed));
}

function cssColor(value, fallback = "") {
  let color = value;
  if (Array.isArray(value)) {
    const rgb = value.map((item) => clampNumber(item, 0, 0, 255));
    color = `rgb(${rgb.slice(0, 3).join(",")})`;
  }
  color = normalizedText(color);
  if (!color) return fallback;
  try {
    return window.CSS?.supports?.("color", color) ? color : fallback;
  } catch (_error) {
    return fallback;
  }
}

function escapeHTML(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function safeImageURL(value) {
  if (!value || typeof value !== "string") return "";
  try {
    const parsed = new URL(value, window.location.origin);
    return parsed.protocol === "https:" ? parsed.href : "";
  } catch (_error) {
    return "";
  }
}

function normalizedText(value) {
  return String(value ?? "").trim();
}

function timestamp(value) {
  if (value === null || value === undefined || value === "") return 0;
  const parsedNumber = Number(value);
  if (typeof value === "number" || /^\d+(?:\.\d+)?$/.test(String(value))) {
    const ms = parsedNumber < 100000000000 ? parsedNumber * 1000 : parsedNumber;
    return ms > 0 && ms <= 8640000000000000 ? ms : 0;
  }
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : 0;
}

const PDD_RECENT_LABELS = new Map([["success","成功"], ["partial","部分成功"], ["station_only","仅查驿站"]]);
const PDD_HISTORY_LABELS = new Map([
  ["running","读取中"], ["complete","已读完"], ["retry","中断，待重试"],
  ["unsupported","当前 HA 环境不支持翻页（需 Chromium）"],
  ["verify","需核对官网登录"], ["skipped","未读取"],
]);

// Shared by the account list and both report variants. Only fixed labels can enter a report.
// Never interpolate account names, raw exception messages or request data into this report.
const LOGIN_RESULTS = {
  success:"同步成功",partial:"部分同步",stale:"沿用旧数据",token_refresh:"临时令牌更新待重试",
  session_expired:"平台明确会话过期",auth:"认证未通过",verify:"需官网验证",limited:"平台限流",
  jd_login_required:"京东要求登录",jd_account_mismatch:"京东账号不一致",
  network:"连接失败",failed:"同步失败",temporary_saved:"已保存临时令牌更新",
  fields_saved:"已保存会话字段变化",switch:"已切换备用登录",reauth_ok:"重新认证或配置成功",
};
const LOGIN_STAGES = {
  sync:"同步",list:"列表首页",page:"后续分页",detail:"物流详情",
  lookup:"手动查件",supplement:"为拼多多补查",save:"本地保存",reauth:"账号配置",
};

function loginHistory(account) {
  const h=account?.login?.history;
  if(!h || !Array.isArray(h.events))return null;
  const number=(v,max)=>Number.isInteger(v) && v>=0 && v<=max;
  if(!number(h.minutes,10080))return null;
  const events=[];
  for(const row of h.events.slice(0,24)){
    if(typeof row?.stage!=="string" || !Object.hasOwn(LOGIN_STAGES,row.stage) ||
       typeof row.outcome!=="string" || !Object.hasOwn(LOGIN_RESULTS,row.outcome) ||
       !number(row.ago,h.minutes) || !number(row.count,768) || row.count===0)continue;
    events.push({ago:row.ago,stage:row.stage,outcome:row.outcome,count:row.count});
  }
  if(!events.length)return null;
  const stats=[];
  for(const name of Object.keys(LOGIN_RESULTS)){
    const count=h.totals?.[name], ago=h.last?.[name];
    if(number(count,768) && count>0 && number(ago,h.minutes))stats.push({name,count,ago});
  }
  const recovery=number(h.recovered,768) && h.recovered>0 && number(h.last_recovery,h.minutes)
    ? {count:h.recovered,minutes:h.last_recovery} : null;
  const expiry=number(h.expiry_after_config,h.minutes)?h.expiry_after_config:null;
  const jdLogin=account.platform==="jd" && number(h.jd_login_after_config,h.minutes)?h.jd_login_after_config:null;
  return {events,stats,minutes:h.minutes,memory:h.persistent===false,recovery,expiry,jdLogin};
}

function loginAge(minutes) {
  if(!minutes)return "最近一次";
  const day=Math.floor(minutes/1440), hr=Math.floor(minutes%1440/60), min=minutes%60;
  return (day?day+"天":"")+(hr?hr+"小时":"")+(min?min+"分钟":"")+"前";
}

// Only recognize stand-alone messages. Additional coverage or login warnings must stay visible.
function browserLimit(a) {
  if (!a.partial || a.reauth || a.stale || a.unavailable ||
      (a.login?.state && !["partial","success","unknown"].includes(a.login.state))) return "";
  if (a.platform==="pdd" && a.pdd_recent_state==="success" && a.pdd_history_state==="unsupported" &&
      a.warning==="当前 HA 环境无法使用 Chromium 翻页，拼多多仍可读取近期订单。") return "pdd";
  if (a.platform==="jd" && (!a.login?.order_state || a.login.order_state==="renderer_unavailable") &&
      (a.warning==="京东订单页需动态加载，当前 HA 环境缺少可用的 Chromium 或 Python 渲染环境，数量未知。" ||
       a.warning==="香港站需要可用的 Chromium 渲染环境。")) return "jd";
  return "";
}

function browserLimitSummary(accounts) {
  const limits=new Set(accounts.map(browserLimit));
  return [limits.has("jd")?"京东数量未知":"",limits.has("pdd")?"拼多多仅近期":""].filter(Boolean).join(" · ");
}

function pddSyncText(account) {
  if (account.platform !== "pdd") return "";
  if (account.reauth || account.unavailable || account.stale) {
    const reason = account.login?.state === "verify" ? "需官网验证" : account.reauth ? "需重新登录" :
      account.unavailable ? "等待首次同步" : "同步失败，保留上次结果";
    return `近期同步：${reason} · 历史订单：状态未知`;
  }
  const summary = account.order_summary || {};
  // Older servers only supplied progress flags. Zero pages does not explain why reading stopped.
  const progress = account.pdd_history_state ??
    (summary.history_loading === 1 ? "running" : summary.history_complete === 1 ? "complete" : "");
  return `近期同步：${PDD_RECENT_LABELS.get(account.pdd_recent_state) || "状态未知"} · 历史订单：${PDD_HISTORY_LABELS.get(progress) || "状态未知"}`;
}

const dateFormats = new Map();
function formatDateTime(value, includeDate = true) {
  const time = timestamp(value);
  if (!time) return normalizedText(value);
  try {
    const options = includeDate
      ? { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }
      : { hour: "2-digit", minute: "2-digit" };
    const locale = navigator.language || "zh-CN";
    const key = locale + includeDate;
    if (!dateFormats.has(key)) dateFormats.set(key, new Intl.DateTimeFormat(locale, options));
    return dateFormats.get(key).format(time);
  } catch (_error) {
    return new Date(time).toLocaleString();
  }
}

function relativeTime(value) {
  const time = timestamp(value);
  if (!time) return normalizedText(value);
  const delta = time - Date.now();
  const abs = Math.abs(delta);
  let unit = "minute";
  let divisor = 60 * 1000;
  if (abs >= 48 * 60 * 60 * 1000) {
    unit = "day";
    divisor = 24 * 60 * 60 * 1000;
  } else if (abs >= 90 * 60 * 1000) {
    unit = "hour";
    divisor = 60 * 60 * 1000;
  }
  try {
    return new Intl.RelativeTimeFormat(navigator.language || "zh-CN", { numeric: "auto" })
      .format(Math.round(delta / divisor), unit);
  } catch (_error) {
    return formatDateTime(time);
  }
}

function arrivalLabel(parcel) {
  if (!["in_transit","out_for_delivery"].includes(canonicalStatus(parcel))) return "";
  const eta = normalizedText(parcel.estimated_delivery || parcel.eta);
  if (eta) return "平台预计 " + formatDateTime(eta).replace(/^(?:预计|预估)/,"");
  // Preserve the carrier's own timing; never extrapolate or infer a percentage.
  const message = normalizedText(parcel.latest_event).slice(0,400);
  const match = message.match(/(?:预计|预估)[于在为【\s]*(今天|今日|明天|明日|后天|\d{1,2}月\d{1,2}日)[】\s]*((?:上午|下午|晚上|中午)?(?:\d{1,2}(?::\d{2}|点|时))?前?)(送达|送到|派送|到达)(?=$|[，。！,!；\s])/);
  return match ? "物流预计 " + match[1] + match[2] + match[3] : "";
}

const TICKET_ORIGIN = {pdd_detail:"订单物流",pdd_cabinet:"订单驿站",pdd_assistant:"快递助手",pdd_station:"多多驿站",pdd_order:"购物订单"};

function parsePickupMessage(value) {
  // Parse only what the user pasted. The message never leaves the browser.
  const text = String(value || "").slice(0, 1500).normalize("NFKC").replaceAll("－","-");
  if (/验证码|校验码|动态码|登录码|密码|支付码|已失效|作废|已取件|旧码|原取件码/.test(text)) return null;
  const labels = text.match(/取件码|取货码|提货码|取件编号/g) || [];
  const match = text.match(/(?:取件码|取货码|提货码|取件编号)\s*(?:是|为|:)?\s*[【\[(]?([a-zA-Z0-9]{1,8}(?:-[a-zA-Z0-9]{1,8}){0,3})(?![\w*•-])/);
  const ticket = match?.[1] || "";
  const digits = ticket.replaceAll("-","");
  if (labels.length!==1 || !/\d/.test(digits) || digits.length<3 || digits.length>12 || /^\d{9,}$/.test(digits)) return null;
  const tracking = text.match(/\b(?:SF|JD|YT|JT|ZT|ZTO|ZJS|ST|YTO|EMS|JDL|ANE|HL|DB|HT|KY)[A-Z0-9-]{6,44}\b/i)?.[0]?.toUpperCase() || "";
  if (ticket.toUpperCase()===tracking || /^(?:SF|JT|JD|YT|ZTO|EMS)\d{6,}$/i.test(ticket)) return null;
  const station = text.match(/(?:已到达|已放入|已送至|暂存(?:于)?|已到|【|请到)\s*([^【】,。;:\n]{1,38}?(?:驿站|自提点|快递柜|代收点|快递超市))/)?.[1] || "";
  return {ticket,tracking:tracking.length>=8 && /\d/.test(tracking) ? tracking : "",station: /\d{7}/.test(station) ? "" : station};
}

function dayKey(value) {
  const d = new Date(value);
  return [d.getFullYear(), d.getMonth()+1, d.getDate()].join("-");
}

function pickupHint(parcel, short = false) {
  if (parcel.source === "pdd" && parcel.timeline_source === "cainiao") {
    return short ? "未提供取件码 · 菜鸟仅补充物流" : "菜鸟仅补充物流。拼多多暂未提供取件码，请查看驿站短信或官方 App。";
  }
  return short ? "未提供取件码" : "暂未获取取件码，请查看驿站通知或官方 App";
}

function maskTracking(value) {
  const text = normalizedText(value);
  if (text.length <= 7) return text ? `${text.slice(0, 2)}•••` : "";
  return `${text.slice(0, 3)}••••${text.slice(-4)}`;
}

function canonicalStatus(parcel) {
  const raw = normalizedText(parcel?.canonical_status || parcel?.status || parcel?.state)
    .toLowerCase()
    .replaceAll("-", "_")
    .replaceAll(" ", "_");
  if (["ready_for_pickup", "pending_pickup", "pickup", "pending"].includes(raw)) {
    return "ready_for_pickup";
  }
  if (["out_for_delivery", "delivering", "courier_delivery", "dispatching"].includes(raw)) {
    return "out_for_delivery";
  }
  if (raw === "pending_shipment") return raw;
  if (["in_transit", "transit", "shipping", "transport", "accepted"].includes(raw)) {
    return "in_transit";
  }
  if (["delivered", "picked_up", "picked", "completed", "complete", "sign", "signed"].includes(raw)) {
    return "delivered";
  }
  if (["exception", "returned", "returning", "cancelled", "canceled", "closed", "lost", "rejected"].includes(raw)) {
    return "exception";
  }
  return "unknown";
}

function parcelTime(parcel) {
  if (parcel?.manual_collection_at) return timestamp(parcel.manual_collection_at);
  const latest = timestamp(parcel?.latest_time);
  if (parcel?.canonical_status === "picked_up" && latest) return latest;
  if (canonicalStatus(parcel) === "delivered") {
    const completed = timestamp(parcel.signed_time) || timestamp(parcel.completed_at);
    if (completed) return completed;
  }
  if (latest) return latest;
  const timeline = Array.isArray(parcel?.timeline) ? parcel.timeline : [];
  return timeline.reduce((max, event) => Math.max(max, timestamp(event.time)), 0);
}

// Use explicit outcomes. A refund request or an ongoing return is still active.
const COMPLETED_ORDERS = new Set([
  "已完成", "已签收", "已取件", "已收货", "已送达", "交易成功", "交易完成", "已评价", "待评价",
]);
const CLOSED_ORDERS = new Set([
  "已取消", "订单取消", "订单已取消", "取消成功", "交易关闭", "交易已关闭", "已关闭", "订单关闭",
  "订单已关闭", "退款成功", "已退款", "退款完成", "已全额退款", "退货退款成功", "已退回", "已退货",
  "换货/补寄成功", "补寄成功", "换货成功", "售后完成", "售后已完成", "退货成功",
  "cancelled", "canceled", "closed", "refunded", "returned",
]);

function finishedOrderStatus(value) {
  return COMPLETED_ORDERS.has(normalizedText(value)) || closedOrderStatus(value);
}

function closedOrderStatus(value) {
  return CLOSED_ORDERS.has(normalizedText(value).toLowerCase().replaceAll("／", "/").replace(/\s*\/\s*/g, "/"));
}

function orderEndTime(row) {
  return orderTime(row.completed_at) || orderTime(row.closed_at) || orderTime(row.refunded_at);
}

function orderTime(value) {
  // A yearless month/day can otherwise be interpreted as 2001 by Date.parse.
  const raw = normalizedText(value);
  if (/^\d{10}(?:\.\d+)?$|^\d{13}$/.test(raw)) return timestamp(raw);
  const match = raw.match(/^(?:下单时间[：:]?\s*)?(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})日?(.*)$/);
  if (!match) return 0;
  const [, year, month, day, suffix] = match;
  const date = [year, month.padStart(2,"0"), day.padStart(2,"0")].join("-");
  const time = suffix.trim().replace(/^T/, "") || "00:00";
  // The shopping sites supply China local time when there is no explicit offset.
  const zone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(time) ? "" : "+08:00";
  return timestamp(`${date}T${time}${zone}`);
}

function eventText(value) {
  const text = normalizedText(value);
  if (/^(SIGN|SIGNED|TMS_SIGN|DELIVERED)$/i.test(text)) return "已签收";
  if (/^CONSIGN$/i.test(text)) return "已发货";
  return text;
}

function accountId(account) {
  return normalizedText(account?.entry_id || account?.id || account?.account_id);
}

// Match the key used by websocket._deduplicate, never a masked tracking number.
function parcelKey(parcel) {
  return normalizedText(parcel.tracking_number).toUpperCase().replace(/[^A-Z0-9]/g, "") ||
    normalizedText(parcel.parcel_id);
}

function linkedIds(parcel) {
  return new Set((parcel.linked_accounts || []).map(accountId).filter(Boolean));
}

function accountName(account) {
  const name = normalizedText(account?.name || account?.account_name || account?.title || account?.alias) || "未命名账号";
  const platform = normalizedText(account?.platform_name || PLATFORM_NAMES[account?.platform]);
  return platform && !name.includes(platform) ? `${platform} · ${name}` : name;
}

class GuoTraceCard extends HTMLElement {
  static getStubConfig() {
    return { type: `custom:${CARD_TAG}`, title: "裹迹", group_by: "status", completed_days: 0, max_items: 0 };
  }

  static getGridOptions() {
    return { columns: 12, min_columns: 4, rows: "auto" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "theme_preset", selector: { select: { options: [
          {value:"auto",label:"跟随 Home Assistant"},
          {value:"ocean",label:"海湾蓝"},
          {value:"meadow",label:"青松绿"},
          {value:"apricot",label:"杏仁橙"},
          {value:"iris",label:"鸢尾紫"},
          {value:"custom",label:"自定义 · 使用下方颜色"},
        ] } } },
        { name: "theme_mode", selector: { select: { options: [
          {value:"auto",label:"自动切换明暗"},
          {value:"light",label:"始终浅色"},
          {value:"dark",label:"始终深色"},
        ] } } },
        { name: "display_mode", selector: { select: { options: [
          { value: "auto", label: "自动（紧凑单列为概览）" },
          { value: "overview", label: "概览 · 折叠已完成" },
          { value: "full", label: "完整 · 搜索与账号状态" },
          { value: "map", label: "包裹地图 · 地图与列表" },
          { value: "summary", label: "仅数量 · 适合公共屏幕" },
        ] } } },
        { name: "show_map", selector: { boolean: {} } },
        { name: "map_width", selector: { number: { min: 35, max: 75, step: 1, mode: "slider", unit_of_measurement: "%" } } },
        { name: "map_height", selector: { number: { min: 320, max: 1200, step: 20, mode: "box", unit_of_measurement: "px" } } },
        { name: "map_columns", selector: { number: { min: 0, max: 4, step: 1, mode: "box" } } },
        { name: "map_image_size", selector: { number: { min: 28, max: 64, step: 2, mode: "slider", unit_of_measurement: "px" } } },
        { name: "show_details", selector: { boolean: {} } },
        { name: "show_notes", selector: { boolean: {} } },
        { name: "entry_ids", selector: { config_entry: { integration: "guotrace", multiple: true } } },
        {
          name: "statuses",
          selector: {
            select: {
              multiple: true,
              mode: "dropdown",
              options: [
                { value: "ready_for_pickup", label: "待取" },
                { value: "out_for_delivery", label: "派送中" },
                { value: "in_transit", label: "运输中" },
                { value: "pending_shipment", label: "待发货" },
                { value: "delivered", label: "已完成" },
                { value: "exception", label: "异常" },
                { value: "unknown", label: "其他" },
              ],
            },
          },
        },
        {
          name: "group_by",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "status", label: "按状态" },
                { value: "account", label: "按账号" },
                { value: "station", label: "按取件驿站" },
                { value: "none", label: "不分组" },
              ],
            },
          },
        },
        {
          name: "sort_by",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "updated", label: "最近更新" },
                { value: "status", label: "状态" },
                { value: "eta", label: "预计送达" },
                { value: "account", label: "账号" },
                { value: "carrier", label: "快递公司" },
              ],
            },
          },
        },
        { name: "completed_days", selector: { number: { min: 0, max: 3650, step: 1, mode: "box", unit_of_measurement: "天" } } },
        { name: "max_items", selector: { number: { min: 0, max: 5000, step: 1, mode: "box", unit_of_measurement: "件" } } },
        {
          name: "density",
          selector: {
            select: {
              options: [
                { value: "comfortable", label: "舒适" },
                { value: "compact", label: "紧凑" },
              ],
            },
          },
        },
        {
          name: "layout",
          selector: {
            select: {
              options: [
                { value: "auto", label: "自动响应" },
                { value: "list", label: "始终单列" },
                { value: "grid", label: "网格" },
              ],
            },
          },
        },
        { name: "columns", selector: { number: { min: 0, max: 4, mode: "box" } } },
        { name: "min_item_width", selector: { number: { min: 220, max: 600, step: 10, mode: "slider", unit_of_measurement: "px" } } },
        { name: "max_item_width", selector: { number: { min: 280, max: 1200, step: 20, mode: "box", unit_of_measurement: "px" } } },
        { name: "content_max_width", selector: { number: { min: 480, max: 2400, step: 40, mode: "box", unit_of_measurement: "px" } } },
        {
          name: "image_position",
          selector: {
            select: {
              options: [
                { value: "auto", label: "自动" },
                { value: "left", label: "左侧" },
                { value: "top", label: "顶部" },
              ],
            },
          },
        },
        {
          name: "image_fit",
          selector: {
            select: {
              options: [
                { value: "cover", label: "裁切填满" },
                { value: "contain", label: "完整显示" },
              ],
            },
          },
        },
        { name: "title_lines", selector: { number: { min: 1, max: 4, mode: "slider", unit_of_measurement: "行" } } },
        { name: "event_lines", selector: { number: { min: 0, max: 8, mode: "slider", unit_of_measurement: "行" } } },
        {
          name: "status_filter_style",
          selector: {
            select: {
              options: [
                { value: "scroll", label: "横向滚动" },
                { value: "wrap", label: "自动换行" },
              ],
            },
          },
        },
        {
          name: "initial_status",
          selector: {
            select: {
              options: [
                { value: "all", label: "全部" },
                { value: "ready_for_pickup", label: "待取" },
                { value: "pending_shipment", label: "待发货" },
                { value: "out_for_delivery", label: "派送中" },
                { value: "in_transit", label: "运输中" },
                { value: "delivered", label: "已完成" },
                { value: "exception", label: "异常" },
              ],
            },
          },
        },
        { name: "show_header", selector: { boolean: {} } },
        { name: "show_sync_time", selector: { boolean: {} } },
        { name: "show_account_selector", selector: { boolean: {} } },
        { name: "show_tools", selector: { boolean: {} } },
        { name: "warning_style", selector: { select: { options: [
          {value:"auto", label:"自动 · 浏览器环境提示收起"},
          {value:"hide_chromium", label:"隐藏 Chromium 横幅，保留其他提醒"},
          {value:"compact", label:"折叠为一行，点击查看"},
          {value:"full", label:"显示详情"},
          {value:"hidden", label:"隐藏账号提醒"},
        ] } } },
        { name: "show_logo", selector: { boolean: {} } },
        { name: "show_status_filter", selector: { boolean: {} } },
        { name: "show_status_counts", selector: { boolean: {} } },
        { name: "status_tabs", selector: {select: {multiple:true, mode:"dropdown",
          options:Object.entries(STATUS_META).filter(([key]) => key !== "all")
            .map(([value, meta]) => ({value, label:meta.label}))}} },
        { name: "show_refresh", selector: { boolean: {} } },
        { name: "show_images", selector: { boolean: {} } },
        { name: "show_title", selector: { boolean: {} } },
        { name: "show_parcel_status", selector: { boolean: {} } },
        { name: "show_timeline", selector: { boolean: {} } },
        { name: "show_account", selector: { boolean: {} } },
        { name: "account_selector", selector: { select: { mode: "dropdown", options: [
          { value: "auto", label: "跟随所属账号设置" },
          { value: "name", label: "显示账号名称" },
          { value: "number", label: "仅显示编号" },
        ] } } },
        { name: "show_platform", selector: { boolean: {} } },
        { name: "show_carrier", selector: { boolean: {} } },
        { name: "show_tracking", selector: { boolean: {} } },
        { name: "show_tracking_number", selector: { boolean: {} } },
        { name: "show_latest_time", selector: { boolean: {} } },
        { name: "show_eta", selector: { boolean: {} } },
        { name: "show_event", selector: { boolean: {} } },
        { name: "show_location", selector: { boolean: {} } },
        { name: "show_pickup", selector: { boolean: {} } },
        { name: "show_pickup_list", selector: { boolean: {} } },
        { name: "show_group_heading", selector: { boolean: {} } },
        { name: "show_completed", selector: { boolean: {} } },
        { name: "show_closed_orders", selector: { boolean: {} } },
        { name: "show_untracked_orders", selector: { boolean: {} } },
        { name: "untracked_mode", selector: { select: { options: [
          {value:"auto",label:"自动 · 概览只看待发货"},
          {value:"pending",label:"只看待发货订单"},
          {value:"all",label:"显示所有符合筛选的订单"},
        ] } } },
        { name: "expand_pending_orders", selector: { boolean: {} } },
        { name: "show_order_hint", selector: { boolean: {} } },
        { name: "order_batch_size", selector: { number: { min:1,max:100,step:1,mode:"box" } } },
        { name: "show_overview_footer", selector: { boolean: {} } },
        { name: "show_limit_note", selector: { boolean: {} } },
        { name: "batch_size", selector: { number: { min:1,max:200,step:1,mode:"box" } } },
        { name: "scroll_mode", selector: { select: { options: [
          {value:"auto",label:"自动 · 手机上随页面滚动"},
          {value:"page",label:"随页面滚动"},
          {value:"card",label:"卡片内滚动（需设置高度）"},
        ] } } },
        { name: "accent_color", selector: { color_rgb: {} } },
        { name: "card_background", selector: { color_rgb: {} } },
        { name: "item_background", selector: { color_rgb: {} } },
        { name: "text_color", selector: { color_rgb: {} } },
        { name: "muted_color", selector: { color_rgb: {} } },
        { name: "map_land_color", selector: { color_rgb: {} } },
        { name: "map_water_color", selector: { color_rgb: {} } },
        { name: "route_color", selector: { color_rgb: {} } },
        { name: "planned_color", selector: { color_rgb: {} } },
        { name: "image_size", selector: { number: { min: 40, max: 140, mode: "slider", unit_of_measurement: "px" } } },
        { name: "font_scale", selector: { number: { min: 0.8, max: 1.4, step: 0.05, mode: "slider" } } },
        { name: "border_radius", selector: { number: { min: 0, max: 32, mode: "slider", unit_of_measurement: "px" } } },
        { name: "card_padding", selector: { number: { min: 0, max: 32, mode: "slider", unit_of_measurement: "px" } } },
        { name: "item_gap", selector: { number: { min: 0, max: 32, mode: "slider", unit_of_measurement: "px" } } },
        { name: "fixed_height", selector: { number: { min: 0, max: 2400, step: 1, mode: "box", unit_of_measurement: "px" } } },
        { name: "card_height", selector: { number: { min: 0, max: 1600, mode: "box", unit_of_measurement: "px" } } },
        { name: "empty_text", selector: { text: {} } },
      ],
      computeLabel: (schema) => ({
        title: "标题",
        entry_ids: "账号",
        statuses: "显示状态",
        show_sync_time: "显示上次同步时间",
        show_account_selector: "显示顶部账号选择器",
        show_tools: "显示完整页搜索、取件工具、快递公司筛选与账号状态",
        warning_style: "账号同步提醒",
        show_status_counts: "显示状态栏数字",
        status_tabs: "状态栏按钮（留空为自动，仅影响按钮）",
        show_title: "显示商品标题",
        show_parcel_status: "显示包裹状态标签",
        show_closed_orders: "显示保留期内的已退款、取消和售后完结订单",
        untracked_mode: "无运单号订单范围",
        expand_pending_orders: "自动展开待发货订单",
        show_order_hint: "提示无运单号订单不计入件数",
        order_batch_size: "每次展开订单笔数",
        show_overview_footer: "显示概览底部的历史和查看全部入口",
        show_limit_note: "显示列表件数上限提示",
        batch_size: "每次加载包裹件数",
        scroll_mode: "列表滚动方式",
        group_by: "分组方式",
        sort_by: "排序方式",
        max_items: "最多显示件数（0 为不限）",
        completed_days: "已结束订单和包裹保留天数（0 为不限）",
        density: "信息密度",
        display_mode: "卡片模式",
        show_map: "完整页显示地图切换（需开启位置显示）",
        map_width: "电脑端地图宽度占比",
        map_height: "地图高度（窄屏自动收缩）",
        map_columns: "地图旁卡片列数（0 自动，窄屏自动减少）",
        map_image_size: "地图商品图片大小（窄屏最大 40 像素）",
        show_details: "点击包裹查看详情（地图模式点查看物流）",
        show_notes: "显示和编辑我的包裹备注",
        layout: "布局模式",
        columns: "网格列数（0 为自动）",
        min_item_width: "包裹卡片最小宽度",
        max_item_width: "包裹卡片最大宽度",
        content_max_width: "内容区最大宽度",
        image_position: "图片位置",
        image_fit: "图片适配",
        title_lines: "标题最多行数",
        event_lines: "物流摘要最多行数（0 不限）",
        status_filter_style: "状态筛选排列",
        initial_status: "默认状态页",
        show_header: "显示顶部标题栏",
        show_logo: "显示 Logo",
        show_status_filter: "显示状态筛选",
        show_refresh: "显示刷新按钮",
        show_images: "显示商品图片",
        show_timeline: "显示物流弹窗入口",
        show_account: "显示所属账号",
        account_selector: "账号下拉框",
        show_platform: "显示平台",
        show_carrier: "显示快递公司",
        show_tracking: "显示运单号标签",
        show_tracking_number: "显示完整运单号",
        show_latest_time: "显示物流或签收时间",
        show_eta: "显示预计送达",
        show_event: "显示物流摘要",
        show_location: "显示最新位置",
        show_pickup: "显示驿站与取件码",
        show_pickup_list: "有待取包裹时显示取件清单",
        show_group_heading: "显示分组标题与时间线",
        show_completed: "显示已结束订单和包裹（含退款成功、已取消）",
        show_untracked_orders: "显示无运单号订单（含待发货）",
        theme_preset: "卡片与地图主题",
        theme_mode: "明暗模式",
        text_color: "自定义 · 正文颜色",
        muted_color: "自定义 · 次要文字",
        map_land_color: "自定义 · 地图陆地",
        map_water_color: "自定义 · 地图水域",
        route_color: "自定义 · 扫描路线（留空按包裹区分）",
        planned_color: "自定义 · 预计方向",
        accent_color: "强调色",
        card_background: "卡片背景色",
        item_background: "包裹项背景色",
        image_size: "图片尺寸",
        font_scale: "字体缩放",
        border_radius: "圆角大小",
        card_padding: "内容边距",
        item_gap: "包裹间距",
        fixed_height: "整卡固定高度（0 为自动，含标题和底部）",
        card_height: "包裹列表最大高度（未固定整卡时生效，0 为自动）",
        empty_text: "空状态提示",
      })[schema.name] || schema.name,
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { ...DEFAULT_CONFIG };
    this._hass = null;
    this._payload = { revision: 0, accounts: [], counts: {}, packages: [] };
    this._loading = false;
    this._loaded = false;
    this._error = "";
    this._activeStatus = "all";
    this._activeAccount = "all";
    this._directory = [];
    this._comparison = null;
    this._visibility = "all";
    this._followOnly = false;
    this._accountScope = "direct";
    this._mapMode = false;
    this._mapSelection = null;
    this._stateSignature = "";
    this._requestSerial = 0;
    this._onNotesChanged = () => {
      if (!this._notesEnabled) return;
      this._reloadSnapshot();
    };
    this._loadTimer = null;
    this._resizeObserver = null;
    this._query = "";
    this._carrier = "";
    this._feedback = "";
    this._nextExpiry = Infinity;
    this._page = 1;
    this._orderPages = new Map();
    // Replacing the list during a native swipe cancels momentum on some phones.
    this._onScrollInput = () => {
      clearTimeout(this._scrollTimer);
      this._scrollTimer = setTimeout(() => {
        this._scrollTimer = null;
        if (this._refreshAfterScroll) this._render(true);
      }, 400);
    };
    this._updateLabel = () => {
      // An always-on dashboard may cross the cutoff without a new HA revision.
      if (Date.now() > this._nextExpiry) {
        this._render(true);
        return;
      }
      const label = this.shadowRoot.querySelector?.(".sync-label");
      if (label) {
        label.hidden = !this._config.show_sync_time && !this._feedback;
        label.textContent = this._feedback || (this._config.show_sync_time ? this._updatedLabel() : "");
      }
    };
  }

  setConfig(config) {
    this._followOnly = false;
    if (!config || typeof config !== "object") throw new Error("GuoTrace 卡片配置无效");
    const density = ["comfortable", "compact"].includes(config.density)
      ? config.density
      : DEFAULT_CONFIG.density;
    const groupBy = ["status", "account", "station", "none"].includes(config.group_by)
      ? config.group_by
      : DEFAULT_CONFIG.group_by;
    const sortBy = ["updated", "status", "eta", "account", "carrier"].includes(config.sort_by)
      ? config.sort_by
      : DEFAULT_CONFIG.sort_by;
    const layout = ["auto", "list", "grid"].includes(config.layout)
      ? config.layout
      : DEFAULT_CONFIG.layout;
    const imagePosition = ["auto", "left", "top"].includes(config.image_position)
      ? config.image_position
      : DEFAULT_CONFIG.image_position;
    const imageFit = ["cover", "contain"].includes(config.image_fit)
      ? config.image_fit
      : DEFAULT_CONFIG.image_fit;
    const filterStyle = ["scroll", "wrap"].includes(config.status_filter_style)
      ? config.status_filter_style
      : DEFAULT_CONFIG.status_filter_style;
    const initialStatus = Object.hasOwn(STATUS_META, config.initial_status)
      ? config.initial_status
      : DEFAULT_CONFIG.initial_status;
    const minItemWidth = clampNumber(config.min_item_width, DEFAULT_CONFIG.min_item_width, 220, 600);
    const maxItemWidth = Math.max(
      minItemWidth,
      clampNumber(config.max_item_width, DEFAULT_CONFIG.max_item_width, 280, 1200),
    );
    const previousEntries = this._config.entry_ids;
    const previousNotes = this._config.show_notes;
    const showDetails = boolValue(config.show_details, DEFAULT_CONFIG.show_details);
    const showTimeline = boolValue(config.show_timeline, DEFAULT_CONFIG.show_timeline);
    const displayMode = ["overview", "full", "summary", "map"].includes(config.display_mode) ? config.display_mode : "auto";
    const overview = displayMode === "overview" || (displayMode === "auto" && layout === "list" && density === "compact");
    const statuses = asArray(config.statuses).map(item => normalizedText(item).toLowerCase());
    const statusTabs = asArray(config.status_tabs).filter(key => Object.hasOwn(STATUS_META, key) && key !== "all");
    const includeHistory = !overview || initialStatus === "delivered" ||
      statuses.some(status => canonicalStatus({status}) === "delivered") || statusTabs.includes("delivered");
    const summaryChanged = (this._config.display_mode === "summary") !== (config.display_mode === "summary");
    this._config = {
      ...DEFAULT_CONFIG,
      ...config,
      theme_preset: Object.hasOwn(PRESETS,config.theme_preset) || config.theme_preset==="custom" ? config.theme_preset : "auto",
      theme_mode: ["light","dark"].includes(config.theme_mode) ? config.theme_mode : "auto",
      title: normalizedText(config.title ?? DEFAULT_CONFIG.title),
      entry_ids: asArray(config.entry_ids),
      statuses,
      status_tabs: statusTabs,
      group_by: groupBy,
      sort_by: sortBy,
      max_items: Math.floor(clampNumber(config.max_items, DEFAULT_CONFIG.max_items, 0, 5000)),
      completed_days: Math.floor(clampNumber(config.completed_days, DEFAULT_CONFIG.completed_days, 0, 3650)),
      density,
      display_mode: displayMode,
      show_map: boolValue(config.show_map, true),
      map_width: Math.round(clampNumber(config.map_width, 62, 35, 75)),
      map_height: Math.round(clampNumber(config.map_height, 620, 320, 1200)),
      map_columns: Math.floor(clampNumber(config.map_columns, 0, 0, 4)),
      map_image_size: Math.round(clampNumber(config.map_image_size, 40, 28, 64)),
      batch_size: Math.floor(clampNumber(config.batch_size, DEFAULT_CONFIG.batch_size, 1, 200)),
      order_batch_size: Math.floor(clampNumber(config.order_batch_size, DEFAULT_CONFIG.order_batch_size, 1, 100)),
      scroll_mode: ["card","page"].includes(config.scroll_mode) ? config.scroll_mode : "auto",
      untracked_mode: ["pending","all"].includes(config.untracked_mode) ? config.untracked_mode : "auto",
      warning_style: ["full","compact","hidden","hide_chromium"].includes(config.warning_style) ? config.warning_style : "auto",
      show_sync_time: boolValue(config.show_sync_time, true),
      show_account_selector: boolValue(config.show_account_selector, true),
      show_tools: boolValue(config.show_tools, true),
      show_status_counts: boolValue(config.show_status_counts, true),
      show_title: boolValue(config.show_title, true),
      show_parcel_status: boolValue(config.show_parcel_status, true),
      show_order_hint: boolValue(config.show_order_hint, !overview),
      show_overview_footer: boolValue(config.show_overview_footer, true),
      show_limit_note: boolValue(config.show_limit_note, !overview),
      show_closed_orders: boolValue(config.show_closed_orders, !overview),
      expand_pending_orders: boolValue(config.expand_pending_orders, !overview),
      show_details: showDetails,
      // Existing shared-screen configurations often suppress both detail links.
      show_notes: boolValue(config.show_notes, DEFAULT_CONFIG.show_notes && (showDetails || showTimeline)),
      layout,
      columns: clampNumber(config.columns, DEFAULT_CONFIG.columns, 0, 4),
      min_item_width: minItemWidth,
      max_item_width: maxItemWidth,
      content_max_width: clampNumber(config.content_max_width, DEFAULT_CONFIG.content_max_width, 480, 2400),
      image_position: imagePosition,
      image_fit: imageFit,
      title_lines: clampNumber(config.title_lines, DEFAULT_CONFIG.title_lines, 1, 4),
      event_lines: clampNumber(config.event_lines, DEFAULT_CONFIG.event_lines, 0, 8),
      status_filter_style: filterStyle,
      initial_status: initialStatus,
      show_header: boolValue(config.show_header, DEFAULT_CONFIG.show_header),
      show_logo: boolValue(config.show_logo, DEFAULT_CONFIG.show_logo),
      show_status_filter: boolValue(config.show_status_filter, DEFAULT_CONFIG.show_status_filter),
      show_refresh: boolValue(config.show_refresh, DEFAULT_CONFIG.show_refresh),
      show_images: boolValue(config.show_images, DEFAULT_CONFIG.show_images),
      show_timeline: showTimeline,
      show_account: boolValue(config.show_account, DEFAULT_CONFIG.show_account),
      show_platform: boolValue(config.show_platform, DEFAULT_CONFIG.show_platform),
      show_carrier: boolValue(config.show_carrier, DEFAULT_CONFIG.show_carrier),
      show_tracking: boolValue(config.show_tracking, DEFAULT_CONFIG.show_tracking),
      show_tracking_number: boolValue(config.show_tracking_number, DEFAULT_CONFIG.show_tracking_number),
      show_latest_time: boolValue(config.show_latest_time, DEFAULT_CONFIG.show_latest_time),
      show_eta: boolValue(config.show_eta, DEFAULT_CONFIG.show_eta),
      show_event: boolValue(config.show_event, DEFAULT_CONFIG.show_event),
      show_location: boolValue(config.show_location, DEFAULT_CONFIG.show_location),
      show_pickup: boolValue(config.show_pickup, DEFAULT_CONFIG.show_pickup),
      show_pickup_list: boolValue(config.show_pickup_list, DEFAULT_CONFIG.show_pickup_list),
      show_group_heading: boolValue(config.show_group_heading, DEFAULT_CONFIG.show_group_heading),
      show_completed: boolValue(config.show_completed, includeHistory),
      show_untracked_orders: boolValue(config.show_untracked_orders, DEFAULT_CONFIG.show_untracked_orders),
      card_background: config.card_background ?? DEFAULT_CONFIG.card_background,
      item_background: config.item_background ?? DEFAULT_CONFIG.item_background,
      image_size: clampNumber(config.image_size, DEFAULT_CONFIG.image_size, 40, 140),
      font_scale: clampNumber(config.font_scale, DEFAULT_CONFIG.font_scale, 0.8, 1.4),
      border_radius: clampNumber(config.border_radius, DEFAULT_CONFIG.border_radius, 0, 32),
      card_padding: clampNumber(config.card_padding, DEFAULT_CONFIG.card_padding, 0, 32),
      item_gap: clampNumber(config.item_gap, DEFAULT_CONFIG.item_gap, 0, 32),
      card_height: clampNumber(config.card_height, DEFAULT_CONFIG.card_height, 0, 1600),
      fixed_height: Math.round(clampNumber(config.fixed_height, DEFAULT_CONFIG.fixed_height, 0, 2400)),
      empty_text: normalizedText(config.empty_text ?? DEFAULT_CONFIG.empty_text),
    };
    this._mapMode = displayMode === "map" && this._canMap;
    this._mapSelection = null;
    if (summaryChanged || previousNotes !== this._config.show_notes ||
        this._activeAccount !== "all" || JSON.stringify(previousEntries) !== JSON.stringify(this._config.entry_ids)) {
      this._directory = [];
      this._comparison = null;
      this._resetAccount("all");
    }
    this._activeStatus = ((initialStatus === "delivered" && !this._config.show_completed) ||
      (statusTabs.length && !statusTabs.includes(initialStatus))) ? "all" : initialStatus;
    this._query = "";
    this._carrier = "";
    this._feedback = "";
    this._closeDetails();
    this._applyVisualConfig();
    this._render();
    this._scheduleLoad(true);
  }

  set hass(value) {
    const first = !this._hass;
    const changedTheme = this._hass?.themes?.darkMode !== value?.themes?.darkMode;
    const changedUser = !first && this._hass.user?.id !== value?.user?.id;
    if (this._hass?.connection !== value?.connection) this._legacyNotes = false;
    this._hass = value;
    if (changedTheme && this._config.theme_mode==="auto") this._applyVisualConfig();
    if (changedUser) {
      this._directory = [];
      this._comparison = null;
      this._resetAccount("all");
      this._render();
    }
    this._watchVisibility();
    const signature = this._revisionSignature(value);
    if (first || changedUser || signature !== this._stateSignature) {
      this._stateSignature = signature;
      this._scheduleLoad(first || changedUser);
    } else if (!this._loaded && !this._loading) {
      this._scheduleLoad(false);
    }
  }

  get hass() {
    return this._hass;
  }

  _watchVisibility() {
    const connection = this._hass?.connection;
    if (!this.isConnected || !connection?.subscribeEvents || this._watchConnection === connection) return;
    this._unwatchVisibility();
    this._watchConnection = connection;
    this._followPromise = connection.subscribeEvents(() => {
      if (this.isConnected && connection === this._watchConnection && this._hass?.user?.is_admin) {
        this._reloadSnapshot();
      }
    }, "guotrace_follows_changed").catch(() => null);
    this._watchPromise = connection.subscribeEvents(() => {
      if (this.isConnected && connection === this._watchConnection) this._reloadVisibility();
    }, "guotrace_visibility_changed").catch(() => null);
  }

  _unwatchVisibility() {
    this._followPromise?.then(remove => remove?.()).catch(() => {});
    this._followPromise = null;
    this._watchConnection = null;
    this._watchPromise?.then(remove => remove?.()).catch(() => {});
    this._watchPromise = null;
  }

  _reloadVisibility() {
    this._closeDetails();
    this._requestSerial++;
    this._loading = this._loaded = false;
    this._comparison = null;
    this._payload = {accounts: [], packages: [], counts: {}};
    this._render();
    this._scheduleLoad(true);
  }

  connectedCallback() {
    this.addEventListener("touchmove", this._onScrollInput, {passive:true});
    this.addEventListener("wheel", this._onScrollInput, {passive:true});
    window.addEventListener("guotrace-notes-changed", this._onNotesChanged);
    this._watchVisibility();
    clearInterval(this._labelTimer);
    this._labelTimer = setInterval(this._updateLabel, 60000);
    if (!this._resizeObserver && "ResizeObserver" in window) {
      this._resizeObserver = new ResizeObserver((entries) => {
        const width = entries[0]?.contentRect?.width || this.getBoundingClientRect().width;
        this._applyResponsiveSize(width);
      });
      this._resizeObserver.observe(this);
    }
    this._applyVisualConfig();
    this._render();
    this._scheduleLoad(false);
  }

  disconnectedCallback() {
    this._disposeMap();
    this.removeEventListener("touchmove", this._onScrollInput);
    this.removeEventListener("wheel", this._onScrollInput);
    clearTimeout(this._scrollTimer);
    this._scrollTimer = null;
    this._refreshAfterScroll = false;
    window.removeEventListener("guotrace-notes-changed", this._onNotesChanged);
    this._unwatchVisibility();
    if (this._loadTimer) window.clearTimeout(this._loadTimer);
    this._loadTimer = null;
    this._requestSerial += 1;
    this._loading = false;
    this._closeDetails();
    clearTimeout(this._feedbackTimer);
    clearInterval(this._labelTimer);
    this._resizeObserver?.disconnect();
    this._resizeObserver = null;
  }

  _applyResponsiveSize(width) {
    const card = this.shadowRoot?.querySelector("ha-card.guotrace");
    if (!card) return;
    const size = width <= 300 ? "tiny" : width <= 420 ? "narrow" : width < 700 ? "compact" : width < 1000 ? "medium" : "wide";
    card.classList.remove("size-tiny", "size-narrow", "size-compact", "size-medium", "size-wide");
    card.classList.add(`size-${size}`);
    const list = this.shadowRoot.querySelector(".gt-map-layout .parcel-scroll");
    if (list) {
      const {map_columns, min_item_width, item_gap, layout} = this._config;
      const room = list.clientWidth - (this._config.show_group_heading ? 23 : 6);
      const minimum = map_columns ? 240 : min_item_width;
      const fit = Math.max(1, Math.floor((room + item_gap) / (minimum + item_gap)));
      list.style.setProperty("--gt-map-cols", String(layout === "list" ? 1 : Math.min(map_columns || 4, fit)));
    }
  }

  getCardSize() {
    if (this._config.fixed_height) return Math.ceil(this._config.fixed_height / 50);
    if (this._config.display_mode === "summary") return 4;
    if (this._mapMode) return Math.ceil((this._config.map_height + 200) / 50);
    if (this._config.card_height) return Math.ceil((this._config.card_height + 160) / 50);
    const count = Math.min(this._visiblePackages().length || 3, 12);
    return Math.max(3, Math.ceil(count * (this._config.density === "compact" ? 0.8 : 1.05)) + 2);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto", min_rows: 3 };
  }

  _registeredAccounts(hass) {
    // The first refresh may fail before HA creates a coordinator. Use only
    // GuoTrace device labels already available to this dashboard.
    if (this._config.display_mode === "summary" || !hass?.devices) return [];
    if (this._registrySource === hass.devices) return this._registryLabels;
    const labels = new Map();
    for (const device of Object.values(hass.devices)) {
      if (device?.disabled_by || device?.manufacturer !== "GuoTrace Community" ||
          !device.identifiers?.some(pair => pair[0] === "guotrace") ||
          device.config_entries?.length !== 1) continue;
      const id = device.config_entries[0];
      const name = normalizedText(device.name || device.name_by_user);
      if (!id || !name) continue;
      const platform_name = normalizedText(device.model).replace(/ parcel account$/, "");
      const platform = Object.keys(PLATFORM_NAMES).find(k => platform_name.startsWith(PLATFORM_NAMES[k])) || "";
      labels.set(id, {entry_id:id, account_name:name, platform, platform_name});
    }
    this._registrySource = hass.devices;
    this._registryLabels = [...labels.values()];
    return this._registryLabels;
  }

  _withMissingAccounts(response, ids) {
    if (!Array.isArray(response?.accounts)) return response;
    const known = new Set(response.accounts.map(accountId));
    const missing = this._registeredAccounts(this._hass).filter(a =>
      !known.has(a.entry_id) && (!ids?.length || ids.includes(a.entry_id)) &&
      (!this._config.entry_ids.length || this._config.entry_ids.includes(a.entry_id)));
    if (!missing.length) return response;
    return {...response, accounts:[...response.accounts, ...missing.map(a => ({
      ...a, unavailable:true, stale:true, warning:"暂无同步数据，请在「设置 → 设备与服务 → 裹迹」检查此账号。"
    }))]};
  }

  _revisionSignature(hass) {
    if (!hass?.states) return "";
    const values = this._registeredAccounts(hass).map(a => "device:" + a.entry_id);
    for (const [entityId, state] of Object.entries(hass.states)) {
      const attributes = state?.attributes || {};
      if (!attributes.guotrace_entry_id && attributes.integration !== "guotrace") continue;
      if (attributes.integration && attributes.integration !== "guotrace") continue;
      const id = attributes.guotrace_entry_id || attributes.entry_id || entityId;
      values.push(`${id}:${attributes.revision ?? state.last_updated ?? state.state}`);
    }
    values.sort();
    return values.join("|");
  }

  _scheduleLoad(immediate) {
    if (!this.isConnected || !this._hass?.callWS) return;
    if (this._loadTimer) window.clearTimeout(this._loadTimer);
    this._loadTimer = window.setTimeout(() => {
      this._loadTimer = null;
      this._load();
    }, immediate ? 0 : 250);
  }

  _reloadSnapshot() {
    if (this._loading) this._reloadAfterLoad = true;
    else this._scheduleLoad(true);
  }

  _resetAccount(id) {
    this._mapSelection = null;
    this._page = 1;
    this._orderPages.clear();
    this._reloadAfterLoad = false;
    // A superseded fetch may still finish, including a previous manual sync.
    ++this._requestSerial;
    clearTimeout(this._loadTimer);
    clearTimeout(this._feedbackTimer);
    this._closeDetails();
    this._loading = this._loaded = false;
    this._error = this._feedback = this._query = this._carrier = "";
    this._activeStatus = this._visibility = "all";
    this._followOnly = false;
    this._accountScope = "direct";
    this._activeAccount = id;
    this._payload = { accounts: [], packages: [], counts: {} };
  }

  _activateAccount(id) {
    if (id === this._activeAccount) return;
    if (id !== "all" && !this._menuAccounts().some(a => accountId(a) === id)) return;
    this._resetAccount(id);
    if (!this._hass?.callWS) this._render();
    return this._load();
  }

  _listRequest() {
    const message = { type: WS_TYPE };
    if (this._config.display_mode === "summary") message.summary_only = true;
    if (this._config.entry_ids.length) message.entry_ids = [...this._config.entry_ids];
    return message;
  }

  get _notesEnabled() {
    return this._config.show_notes && this._config.display_mode !== "summary" &&
      !!this._hass?.user?.id && !this._legacyNotes;
  }

  async _readPackages(message) {
    if (!this._notesEnabled || message.summary_only) return this._hass.callWS(message);
    const hass = this._hass;
    try {
      return await hass.callWS({ ...message, include_notes: true });
    } catch (error) {
      // Old backends reject unknown fields before running the command.
      // Never repeat a refresh on a timeout or any other error.
      if (error?.code !== "invalid_format" || hass.user.id !== this._hass?.user?.id) throw error;
      this._legacyNotes = true;
      return hass.callWS(message);
    }
  }

  _indexAccounts(response, signature) {
    // Retain labels and membership only. Never reuse a merged parcel as an
    // individual account's title, pickup code, image, status or timeline.
    const accounts = this._accounts(response);
    this._directory = accounts.map(a => ({
      entry_id: accountId(a), name: a.name || a.account_name || a.title || a.alias,
      platform: a.platform, platform_name: a.platform_name, unavailable: a.unavailable,
    }));
    const shared = new Map();
    const platforms = new Map(accounts.map(a => [accountId(a), a.platform]));
    for (const parcel of response.packages || []) {
      const links = linkedIds(parcel);
      const key = parcelKey(parcel);
      if (links.size < 2 || !key) continue;
      const seen = new Set();
      for (const id of links) {
        const platform = platforms.get(id);
        if (!platform) continue;
        if (seen.has(platform)) {
          if (!shared.has(platform)) shared.set(platform, new Set());
          shared.get(platform).add(key);
        }
        seen.add(platform);
      }
    }
    const incomplete = new Set(accounts.filter(a => a.stale || a.partial).map(a => a.platform));
    this._comparison = { shared, incomplete, signature, revisions: new Set(String(response.revision || "").split("|")) };
  }

  _menuAccounts() {
    return this._directory.length ? this._directory : this._accounts();
  }

  _comparisonPlatform() {
    const selected = this._directory.find(a => accountId(a) === this._activeAccount);
    if (!selected?.platform) return "";
    return this._directory.some(a => a !== selected && a.platform === selected.platform) ? selected.platform : "";
  }

  _isShared(parcel) {
    if (this._activeAccount === "all") return false;
    return this._comparison?.shared.get(this._comparisonPlatform())?.has(parcelKey(parcel)) || false;
  }

  _refreshFeedback(accounts, expected = []) {
    const missing = expected.filter(id => !accounts.some(a => accountId(a) === id)).length;
    if (!accounts.length) return missing ? "所选账号暂不可用" : "暂无可同步账号";
    const delayed = accounts.filter(a => a.retry_after > 0);
    const wait = Math.max(0, ...delayed.map(a => a.retry_after));
    const failed = accounts.filter(a => !a.retry_after && a.stale).length;
    const limited = accounts.filter(a => !a.retry_after && browserLimit(a));
    const check = accounts.filter(a => !a.retry_after && !a.stale && (a.partial || a.warning) && !browserLimit(a)).length;
    const done = accounts.length - delayed.length - failed - check - limited.length;
    return [
      done ? `已刷新 ${done} 个账号` : "",
      check ? `${check} 个需核对` : "",
      failed ? `${failed} 个同步失败` : "",
      missing ? `${missing} 个不可用` : "",
      browserLimitSummary(limited),
      wait ? `${delayed.length} 个请在 ${wait} 秒后重试` : "",
    ].filter(Boolean).join(" · ");
  }

  async _load(force = false, scope = "current") {
    if (!this._hass?.callWS || this._loading) return;
    const request = ++this._requestSerial;
    this._loading = true;
    this._error = "";
    if (force) {
      clearTimeout(this._feedbackTimer);
      this._feedback = scope === "all" || this._activeAccount === "all"
        ? "正在刷新全部账号…" : "正在刷新当前账号…";
    }
    if (force || !this._loaded) this._render(true);
    const signature = this._stateSignature;
    const message = this._listRequest();
    const single = this._activeAccount !== "all";
    if (single) message.entry_ids = [this._activeAccount];
    if (this._accountScope !== "direct" && message.entry_ids?.length === 1) {
      message.account_scope = this._accountScope;
    }
    const refreshAllFromSingle = force && single && scope === "all";
    if (force && !refreshAllFromSingle) {
      message.refresh = true;
      if (single) message.refresh_entry_id = this._activeAccount;
    }
    // The card groups multiple provider states together, e.g. picked_up and delivered.
    // Apply status and age filters locally after normalizing the full response.
    try {
      // Synchronize the configured scope once. A selected account always reads
      // its own snapshot, never details from the merged waybill response.
      let refreshed = null;
      if (refreshAllFromSingle) {
        refreshed = await this._hass.callWS({ ...this._listRequest(), refresh: true });
        if (request !== this._requestSerial) return;
      }
      let response = await this._readPackages(message);
      if (request !== this._requestSerial) return;
      if (message.summary_only) {
        // Never downgrade to a detailed request if the server is out of date.
        if (response?.summary_only !== true || !response.counts) throw new Error("summary");
        const counts = {};
        for (const key of ["total", "ready_for_pickup", "in_transit", "out_for_delivery",
            "completed", "pending_shipment", "exception", "unknown"]) {
          const n = response.counts[key];
          if (!Number.isSafeInteger(n) || n < 0) throw new Error("counts");
          counts[key] = n;
        }
        const { account_count, attention, retry_after } = response;
        if (![account_count, attention, retry_after].every(n => Number.isSafeInteger(n) && n >= 0)) {
          throw new Error("summary");
        }
        const pending_orders = Number.isSafeInteger(response.pending_orders) && response.pending_orders > 0
          ? response.pending_orders : 0;
        this._payload = { accounts: [], packages: [], counts, account_count, attention, pending_orders };
        this._loaded = true;
        if (force) this._feedback = retry_after ? `请在 ${retry_after} 秒后重试`
          : attention ? "请核对同步状态" : account_count ? "同步完成" : "暂无可同步账号";
        return;
      }
      response = this._withMissingAccounts(response, message.entry_ids);
      if (refreshed) refreshed = this._withMissingAccounts(refreshed, this._config.entry_ids);
      if (!single) {
        this._indexAccounts(response, signature);
      } else if (!response.scope_counts && (refreshed || this._comparisonPlatform() && (force ||
          this._comparison?.signature !== signature || !this._comparison?.revisions.has(response.revision)))) {
        // Reuse the aggregate for membership, or read cached snapshots without refreshing.
        const combined = refreshed || this._withMissingAccounts(
          await this._hass.callWS(this._listRequest()).catch(() => null), this._config.entry_ids);
        if (request !== this._requestSerial) return;
        if (combined?.accounts?.some(a => accountId(a) === this._activeAccount) &&
            (!response.revision || combined.revision?.split("|").includes(response.revision))) {
          this._indexAccounts(combined, signature);
        } else {
          this._comparison = null;
        }
      }
      if (single && response?.accounts?.length) {
        const current = response.accounts.find(a => accountId(a) === this._activeAccount);
        if (current) this._directory = this._directory.map(a => accountId(a) === this._activeAccount
          ? {...a, name:current.account_name || current.name || a.name, unavailable:current.unavailable} : a);
      }
      if (response.scope_counts || !this._comparison || !this._comparisonPlatform()) this._visibility = "all";
      if (!response.scope_counts) this._accountScope = "direct";
      const allowed = new Set(message.entry_ids);
      const accounts = Array.isArray(response?.accounts) ? response.accounts : [];
      const packages = Array.isArray(response?.packages) ? response.packages : [];
      this._payload = {
        revision: response?.revision ?? Date.now(),
        organizer: response.organizer === true,
        station_aliases: Array.isArray(response.station_aliases) ? response.station_aliases : [],
        scope_counts: response.scope_counts,
        scope_orders: response.scope_orders,
        hidden_items: Array.isArray(response?.hidden_items) ? response.hidden_items : [],
        accounts: accounts.filter(a => !allowed.size || allowed.has(accountId(a))),
        counts: response?.counts && typeof response.counts === "object" ? response.counts : {},
        packages: packages.filter(p =>
          (!response.scope_counts || (p.account_scope || "direct") === this._accountScope) &&
          (!allowed.size || (allowed.has(normalizedText(p.entry_id || p.account_id)) &&
            !p.linked_accounts?.some(a => !allowed.has(accountId(a)))))),
        updated_at: response?.updated_at || response?.last_update || "",
      };
      this._loaded = true;
      this._error = "";
      if (force) {
        const targets = refreshed?.accounts || this._payload.accounts;
        const expected = refreshed ? this._config.entry_ids : message.entry_ids;
        this._feedback = this._refreshFeedback(targets, expected);
      }
    } catch (error) {
      if (request !== this._requestSerial) return;
      this._feedback = "";
      this._error = "无法读取包裹数据，请检查 HA 连接和集成状态";
    } finally {
      if (request === this._requestSerial) {
        this._loading = false;
        this._render(true);
        if (this._reloadAfterLoad) {
          this._reloadAfterLoad = false;
          this._scheduleLoad(true);
        }
        if (force && this._feedback) {
          clearTimeout(this._feedbackTimer);
          this._feedbackTimer = setTimeout(() => {
            this._feedback = "";
            this._updateLabel();
          }, 5000);
        }
      }
    }
  }

  _applyVisualConfig() {
    if (!this.style) return;
    const cfg=this._config;
    const dark=cfg.theme_mode==="auto"
      ? !!(this._hass?.themes?.darkMode ?? window.matchMedia?.("(prefers-color-scheme: dark)")?.matches)
      : cfg.theme_mode==="dark";
    const visual=cardTheme(cfg,dark);
    const {accent,base:cardBackground,tile:itemBackground}=visual;
    this._mapTheme=visual.map;
    this._mapHandle?.setTheme?.(visual.map);
    const colors={
      "--primary-text-color":visual.ink, "--secondary-text-color":visual.muted,
      "--gt-surface":cardBackground,"--gt-plan":visual.map.planned,
      "--gt-dialog-base":dark ? "#1c1c1e" : "#fff",
      "--gt-trace":visual.map.route,"--gt-ink":visual.ink,
      "--gt-color-scheme":visual.ink?(dark?"dark":"light"):"",
    };
    for(const [name,color] of Object.entries(colors)){
      if(color)this.style.setProperty(name,color);
      else this.style.removeProperty(name);
    }
    this.style.setProperty("--gt-accent", accent);
    this.style.setProperty("--gt-image-size", `${this._config?.image_size || DEFAULT_CONFIG.image_size}px`);
    this.style.setProperty("--gt-card-height", this._config?.card_height ? `${this._config.card_height}px` : "none");
    this.style.setProperty("--map-width", this._config.map_width + "%");
    this.style.setProperty("--map-height", this._config.map_height + "px");
    this.style.setProperty("--gt-fixed-height", this._config.fixed_height ? `${this._config.fixed_height}px` : "auto");
    this.style.setProperty("--gt-min-item-width", `${this._config?.min_item_width || DEFAULT_CONFIG.min_item_width}px`);
    this.style.setProperty("--gt-max-item-width", `${this._config?.max_item_width || DEFAULT_CONFIG.max_item_width}px`);
    this.style.setProperty("--gt-content-max-width", `${this._config?.content_max_width || DEFAULT_CONFIG.content_max_width}px`);
    this.style.setProperty("--gt-title-lines", String(this._config?.title_lines || DEFAULT_CONFIG.title_lines));
    this.style.setProperty("--gt-event-lines", String(this._config?.event_lines || DEFAULT_CONFIG.event_lines));
    this.style.setProperty("--gt-font-scale", String(this._config?.font_scale || DEFAULT_CONFIG.font_scale));
    this.style.setProperty("--gt-border-radius", `${this._config?.border_radius ?? DEFAULT_CONFIG.border_radius}px`);
    this.style.setProperty("--gt-card-padding", `${this._config?.card_padding ?? DEFAULT_CONFIG.card_padding}px`);
    this.style.setProperty("--gt-item-gap", `${this._config?.item_gap ?? DEFAULT_CONFIG.item_gap}px`);
    if (cardBackground) this.style.setProperty("--gt-custom-card-background", cardBackground);
    else this.style.removeProperty("--gt-custom-card-background");
    if (itemBackground) this.style.setProperty("--gt-custom-item-background", itemBackground);
    else this.style.removeProperty("--gt-custom-item-background");
  }

  _accounts(payload = this._payload) {
    const response = Array.isArray(payload?.accounts) ? payload.accounts : [];
    const derived = new Map();
    for (const parcel of payload?.packages || []) {
      const id = normalizedText(parcel.entry_id || parcel.account_id);
      if (!id) continue;
      derived.set(id, {
        entry_id: id,
        name: normalizedText(parcel.account_name || parcel.account || parcel.account_alias) || id,
        platform: normalizedText(parcel.source),
        platform_name: PLATFORM_NAMES[normalizedText(parcel.source)] || normalizedText(parcel.source),
        last_update: parcel.updated_at || parcel.latest_time,
      });
    }
    for (const item of response) {
      const id = accountId(item);
      if (id) derived.set(id, item);
    }
    return [...derived.values()].filter(a => !this._config.entry_ids.length || this._config.entry_ids.includes(accountId(a)))
      .sort((a, b) => accountId(a).localeCompare(accountId(b)));
  }

  _keepFinished(time, source) {
    const { show_completed, completed_days } = this._config;
    if (!show_completed) return false;
    if (!completed_days) return true;
    // Legacy PDD history contains undated, finished orders. A new sync doesn't
    // establish that an order belongs within the user's selected time window.
    if (!time) return source !== "pdd";
    const expiry = time + completed_days * 86400000;
    if (expiry < Date.now()) return false;
    this._nextExpiry = Math.min(this._nextExpiry, expiry);
    return true;
  }

  _retainedOrders(account) {
    const orders = account.untracked_orders;
    const pendingOnly = this._config.untracked_mode === "pending" ||
      (this._config.untracked_mode === "auto" && this._overview);
    const enabled = this._config.show_untracked_orders;
    if (!Array.isArray(orders) || !orders.length) {
      if (enabled && !pendingOnly && this._config.show_completed && !this._config.completed_days) return account;
      return {...account, untracked_orders:[], order_summary:{...account.order_summary, without_tracking:0}};
    }
    const retained = !enabled ? [] : orders.filter(row => {
      if (row.kind === "pending_shipment" && !finishedOrderStatus(row.status)) return true;
      if (pendingOnly || (!this._config.show_closed_orders && closedOrderStatus(row.status))) return false;
      if (!finishedOrderStatus(row.status)) return true;
      // No tracking number: platforms often expose only the order creation date.
      const time = orderEndTime(row) || orderTime(row.order_time) || orderTime(row.date);
      return this._keepFinished(time, row.source || account.platform);
    }).map(row => row.kind === "pending_shipment" && finishedOrderStatus(row.status)
      ? {...row, kind:"order"} : row);
    return {
      ...account, untracked_orders: retained,
      order_summary: { ...account.order_summary, without_tracking: retained.length },
    };
  }

  _basePackages() {
    const configuredStatuses = new Set(this._config.statuses);
    const selectedEntryIds = new Set(this._config.entry_ids);
    return (this._payload?.packages || []).filter((parcel) => {
      const entryId = normalizedText(parcel.entry_id || parcel.account_id);
      if (selectedEntryIds.size && !selectedEntryIds.has(entryId)) return false;
      if (this._activeAccount !== "all" && (entryId !== this._activeAccount ||
          parcel.linked_accounts?.some(a => accountId(a) !== this._activeAccount))) return false;
      const status = canonicalStatus(parcel);
      const rawStatus = normalizedText(parcel.canonical_status || parcel.status).toLowerCase();
      if (configuredStatuses.size && !configuredStatuses.has(status) && !configuredStatuses.has(rawStatus)) return false;
      const fields = [rawStatus, parcel.raw_status, parcel.latest_event, parcel.status];
      const closed = (status === "exception" || status === "unknown" || status === "pending_shipment") &&
        fields.some(finishedOrderStatus);
      if (status === "delivered" || closed) {
        if (!this._config.show_closed_orders && fields.some(closedOrderStatus)) return false;
        const time = orderEndTime(parcel) || parcelTime(parcel) || orderTime(parcel.signed_time) ||
          orderTime(parcel.order_time) || orderTime(parcel.date);
        return this._keepFinished(time, parcel.source);
      }
      return true;
    });
  }

  get _overview() {
    const cfg = this._config;
    return cfg.display_mode === "overview" ||
      (cfg.display_mode === "auto" && cfg.layout === "list" && cfg.density === "compact");
  }

  _accountLabel(account, accounts = this._menuAccounts(), selector = false) {
    const id = accountId(account);
    const mode = selector ? this._config.account_selector : "auto";
    if (mode === "name" || (mode !== "number" && this._config.show_account)) {
      const name = accountName(account);
      const same = accounts.filter(a => accountName(a) === name);
      return same.length > 1 ? name + " (" + (same.findIndex(a => accountId(a) === id) + 1) + ")" : name;
    }
    const platform = this._config.show_platform && PLATFORM_NAMES[account?.platform];
    const index = accounts.findIndex(a => accountId(a) === id);
    return `${platform || "账号"} ${index < 0 ? "" : index + 1}`.trim();
  }

  _matchingPackages() {
    const query = this._query.trim().toLowerCase();
    return this._basePackages().filter(p => {
      if (this._followOnly && !this._followLinks(p).some(link => link.followed)) return false;
      if (this._carrier && normalizedText(p.carrier || p.company) !== this._carrier) return false;
      if (!query) return true;
      const fields = [p.title, p.carrier, p.company];
      if (this._notesEnabled) fields.push(p.note);
      if (this._config.show_tracking) fields.push(this._config.show_tracking_number
        ? p.tracking_number : p.masked_tracking_number || maskTracking(p.tracking_number));
      return fields.some(value => normalizedText(value).toLowerCase().includes(query));
    });
  }

  _accountFilteredPackages() {
    const parcels = this._matchingPackages();
    if (this._visibility === "all") return parcels;
    return parcels.filter(p => this._isShared(p) === (this._visibility === "shared"));
  }

  _visibilityFilter() {
    const counts = this._payload.scope_counts;
    if (counts) {
      const tabs = [["direct", "本账号"], ["linked", "关联号码"], ["uncertain", "待确认"]];
      const current = this._accountScope;
      const help = current === "linked" ? "菜鸟通过绑定号码返回的包裹，不计入本账号。" :
        current === "uncertain" ? "菜鸟提供的信息不足以确认归属，暂不计入本账号。" :
        !counts.direct && (counts.linked || counts.uncertain)
          ? "已同步的包裹都在「关联号码」或「待确认」。点上方分组查看，可在裹迹账号配置中调整传感器统计范围。" : "";
      const buttons = tabs.map(([key, label]) => {
        const pending = Number(this._payload.scope_orders?.[key]) || 0;
        const orders = this._config.show_untracked_orders && pending > 0 ? ` · 待发货 ${pending}` : "";
        return `<button type="button" data-scope="${key}" aria-pressed="${key === current}">${label} <b>${Number(counts[key]) || 0}</b>${orders}</button>`;
      }).join("");
      return `<nav class="visibility" aria-label="按包裹来源筛选" title="显示各组未隐藏的运单总数，搜索和状态筛选仅作用于当前组">${buttons}</nav>${help ? `<div class="scope-help">${help}</div>` : ""}`;
    }
    if (this._payload.accounts?.some(a => a.unavailable && accountId(a) === this._activeAccount)) return "";
    const platform = this._comparisonPlatform();
    if (!this._loaded || !platform ||
        !this._payload.accounts.some(a => accountId(a) === this._activeAccount)) return "";
    if (!this._comparison) return '<div class="inline-warning" role="status">暂时无法对比账号，当前显示本账号全部包裹。</div>';
    const matches = this._matchingPackages();
    const shared = matches.filter(p => this._isShared(p)).length;
    const options = [["all", "本账号全部", matches.length], ["only", "仅此账号", matches.length - shared],
      ["shared", "多个账号可见", shared]];
    return `<nav class="visibility" aria-label="按同平台账号对比运单" title="仅比较此卡片内同平台账号当前同步到的运单">
      ${options.map(([value, label, count]) => `<button type="button" data-visibility="${value}" aria-pressed="${this._visibility === value}">${label} <b>${count}</b></button>`).join("")}
    </nav>${this._comparison.incomplete.has(platform) ? '<div class="inline-warning">同平台有账号数据不完整，仅比较已同步的运单。</div>' : ""}`;
  }

  _visiblePackages() {
    let parcels = this._accountFilteredPackages();
    if (this._activeStatus !== "all") {
      parcels = parcels.filter((parcel) => canonicalStatus(parcel) === this._activeStatus);
    } else if (this._overview && this._config.show_status_filter) {
      parcels = parcels.filter(p => canonicalStatus(p) !== "delivered");
    }
    const sorted = [...parcels].sort((left, right) => this._compareParcels(left, right));
    return this._config.max_items ? sorted.slice(0, this._config.max_items) : sorted;
  }

  _compareParcels(left, right) {
    const sortBy = this._config.sort_by;
    if (this._overview && sortBy === "updated") {
      const priority = p => ({ ready_for_pickup: 0, exception: 1 }[canonicalStatus(p)] ?? 2);
      const diff = priority(left) - priority(right);
      if (diff) return diff;
    }
    if (sortBy === "status") {
      const leftOrder = STATUS_META[canonicalStatus(left)]?.order ?? 99;
      const rightOrder = STATUS_META[canonicalStatus(right)]?.order ?? 99;
      if (leftOrder !== rightOrder) return leftOrder - rightOrder;
    } else if (sortBy === "eta") {
      const leftEta = timestamp(left.estimated_delivery || left.eta) || Number.MAX_SAFE_INTEGER;
      const rightEta = timestamp(right.estimated_delivery || right.eta) || Number.MAX_SAFE_INTEGER;
      if (leftEta !== rightEta) return leftEta - rightEta;
    } else if (sortBy === "account") {
      const comparison = normalizedText(left.account_name || left.account).localeCompare(
        normalizedText(right.account_name || right.account),
        navigator.language || "zh-CN",
      );
      if (comparison) return comparison;
    } else if (sortBy === "carrier") {
      const comparison = normalizedText(left.carrier || left.company).localeCompare(
        normalizedText(right.carrier || right.company),
        navigator.language || "zh-CN",
      );
      if (comparison) return comparison;
    }
    return parcelTime(right) - parcelTime(left);
  }

  _statusCounts() {
    const counts = Object.fromEntries(Object.keys(STATUS_META).map(key => [key, 0]));
    for (const parcel of this._accountFilteredPackages()) {
      const status = canonicalStatus(parcel);
      counts.all += 1;
      counts[status] = (counts[status] || 0) + 1;
    }
    return counts;
  }

  _groups(parcels) {
    if (this._config.group_by === "none") return [{ key: "all", label: "全部包裹", parcels }];
    const groups = new Map();
    for (const parcel of parcels) {
      let key;
      let label;
      if (this._config.group_by === "station") {
        const waiting = canonicalStatus(parcel) === "ready_for_pickup";
        const station = this._config.show_pickup && waiting ? this._stationName(parcel) : "";
        key = station ? "station:" + station : waiting ? "pickup" : "other";
        label = station || (waiting ? "待取包裹" : "其他包裹");
      } else if (this._config.group_by === "account" && this._activeAccount === "all" && linkedIds(parcel).size > 1) {
        key = "shared";
        label = "多个账号可见";
      } else if (this._config.group_by === "account" && ["linked", "uncertain"].includes(parcel.account_scope)) {
        key = parcel.account_scope;
        label = key === "linked" ? "关联号码" : "待确认";
      } else if (this._config.group_by === "account") {
        key = normalizedText(parcel.entry_id || parcel.account_id) || "unknown-account";
        label = this._accountLabel({ entry_id: key, account_name: parcel.account_name || parcel.account || parcel.account_alias, platform: parcel.source });
      } else {
        key = canonicalStatus(parcel);
        label = STATUS_META[key]?.label || "其他";
      }
      if (!groups.has(key)) groups.set(key, { key, label, parcels: [] });
      groups.get(key).parcels.push(parcel);
    }
    return [...groups.values()].sort((left, right) => {
      if (this._config.group_by === "status") {
        return (STATUS_META[left.key]?.order ?? 99) - (STATUS_META[right.key]?.order ?? 99);
      }
      if (this._config.group_by === "station" && (left.key === "other" || right.key === "other"))
        return Number(left.key === "other") - Number(right.key === "other");
      return left.label.localeCompare(right.label, globalThis.navigator?.language || "zh-CN");
    });
  }

  _latestUpdate() {
    const accounts = this._payload.accounts || [];
    if (this._activeAccount !== "all") {
      const a = accounts.find(item => accountId(item) === this._activeAccount);
      return a?.updated_at || a?.last_update || "";
    }
    return this._payload.updated_at || Math.max(0, ...accounts.map(a => timestamp(a.updated_at || a.last_update)));
  }

  _updatedLabel() {
    if (this._config.display_mode === "summary") {
      if (!this._loaded) return "等待首次同步";
      if (!this._payload.account_count) return "暂无可用账号";
      return `共 ${this._payload.counts.total} 件 · 已完成 ${this._payload.counts.completed} 件`;
    }
    const t = this._latestUpdate();
    const prefix = this._activeAccount === "all" && this._accounts().length > 1 ? "最近同步" : "更新于";
    return t ? `${prefix} ${relativeTime(t)}` : "等待首次同步";
  }

  _tools(accounts) {
    if (this._overview || !this._config.show_tools) return "";
    const carriers = [...new Set(this._basePackages().map(p => normalizedText(p.carrier || p.company)).filter(Boolean))].sort();
    const selected = accounts.filter(a => this._activeAccount === "all" || accountId(a) === this._activeAccount);
    const issues = selected.filter(a => (a.warning || a.partial || a.stale) && !browserLimit(a)).length;
    const status = issues ? `${issues} 个需关注` :
      selected.some(a=>browserLimit(a)==="jd") ? "京东数量未知" :
      selected.some(a=>browserLimit(a)==="pdd") ? "仅近期" : `${selected.length} 个正常`;
    const health = selected.map(a => {
      const limit=browserLimit(a);
      const label = limit==="jd" ? "数量未知" : limit==="pdd" ? "仅近期" :
        a.login?.state==="verify" ? "需官网验证" : a.reauth ? "需重新登录" : a.login?.state==="token_refresh" ? "令牌更新待重试" : a.stale ? "同步失败" : a.partial ? "数据不完整" : a.warning ? "需核对" : "正常";
      const summary = a.order_summary || {};
      const sync = limit==="jd" ? a.warning : pddSyncText(a);
      const history = summary.history_loading ? (sync ? "" : " · 正在后台读取历史订单…") :
        summary.history_pages && !a.stale ? ` · 已读取 ${Number(summary.visible)} 笔订单（${Number(summary.history_pages)} 页${summary.history_complete ? "" : "，未读完"}）` : "";
      const extra = history + (summary.without_tracking ? ` · ${Number(summary.without_tracking)} 笔无运单号` : "");
      const updated = a.updated_at ? formatDateTime(a.updated_at) : "等待同步";
      const detail = sync ? `<span class="pdd-sync">${escapeHTML(sync)}</span>` : "";
      return `<li><strong>${escapeHTML(this._accountLabel(a))}</strong><span>${label} · ${escapeHTML(updated)}${extra}</span>${detail}</li>`;
    }).join("");
    return `<div class="tools">
      <input type="search" class="search" aria-label="搜索包裹" autocomplete="off" placeholder="搜索商品${this._notesEnabled ? "、备注" : ""}、快递公司${this._config.show_tracking ? "或单号尾号" : ""}" value="${escapeHTML(this._query)}">
      ${this._config.show_carrier ? `<select class="carrier-filter" aria-label="筛选快递公司"><option value="">全部快递公司</option>
        ${carriers.map(c => `<option value="${escapeHTML(c)}" ${c === this._carrier ? "selected" : ""}>${escapeHTML(c)}</option>`).join("")}</select>` : ""}
      ${health ? `<details class="health"><summary>账号状态 · ${status}</summary><ul>${health}</ul></details>` : ""}
    </div>`;
  }

  _refreshButtons() {
    if (!this._config.show_refresh) return "";
    const single = this._activeAccount !== "all";
    const button = (scope, label) => `<button class="refresh ${this._loading ? "loading" : ""}"
      type="button" data-refresh="${scope}" ${this._loading ? "disabled" : ""}>
      <span aria-hidden="true">↻</span>${label}</button>`;
    return `<div class="refresh-actions">
      ${single ? button("current", "刷新当前账号") : ""}
      ${button("all", "刷新全部账号")}
    </div>`;
  }

  _header(title, accountSelector = "") {
    const updatedLabel = escapeHTML(this._feedback || this._updatedLabel());
    return this._config.show_header
      ? `<header class="card-header">
          <div class="brand" title="裹迹 · GuoTrace v${CARD_VERSION}">
            ${this._config.show_logo ? `<span class="brand-logo-wrap"><img class="brand-logo" src="/guotrace/guotrace-logo.png" alt="" aria-hidden="true"><span class="brand-fallback" aria-hidden="true">📦</span></span>` : ""}
            <span class="brand-copy"><strong>${title}</strong>${this._config.show_sync_time || this._feedback ? `<small class="sync-label" role="status">${updatedLabel}</small>` : ""}</span>
          </div>
          <div class="header-actions">${this._config.show_account_selector ? accountSelector : ""}${this._refreshButtons()}</div>
        </header>`
      : "";
  }

  _shellAttributes() {
    return this._config.fixed_height ? 'tabindex="0" role="region" aria-label="包裹卡片滚动区域"' : "";
  }

  _renderSummary(scroll) {
    const { counts, account_count: accounts, attention } = this._payload;
    const metrics = [
      ["ready_for_pickup", "待取件", "#00ab87"],
      ["out_for_delivery", "派送中", "var(--gt-accent)"],
      ["in_transit", "运输中", "#8976ec"],
      ["exception", "异常", "#f17544"],
    ];
    const title = escapeHTML(this._config.title || "裹迹");
    const extra = [];
    if (counts.pending_shipment) extra.push(`待发货 ${counts.pending_shipment} 件`);
    if (this._config.show_untracked_orders && this._payload.pending_orders) {
      extra.push(`待发货订单 ${this._payload.pending_orders} 笔`);
    }
    if (counts.unknown) extra.push(`状态未知 ${counts.unknown} 件`);
    const warning = this._error
      ? (this._loaded ? "读取失败，显示上次统计" : "无法读取统计，请检查连接和集成版本")
      : attention ? `${attention} 个账号需核对，统计可能不完整` : "";
    const grid = metrics.map(([key, label, color]) => `
      <div class="metric" style="--signal:${color}">
        <span>${label}</span><b>${counts[key]}</b>
      </div>`).join("");
    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card class="guotrace summary${this._config.fixed_height ? " fixed-height" : ""}" aria-label="${title}包裹统计">
        <div class="card-shell" ${this._shellAttributes()}>
          ${this._header(title)}
          <main class="totals" aria-busy="${this._loading}" aria-live="polite">
            ${accounts ? `<div class="metrics">${grid}</div>`
              : warning ? "" : `<div class="quiet">${this._loaded ? "暂无可用账号，请检查集成" : "正在读取统计…"}</div>`}
            ${extra.length ? `<div class="additional">${extra.join(" · ")}</div>` : ""}
            ${warning ? `<div class="inline-warning" role="status">${warning}</div>` : ""}
          </main>
        </div>
      </ha-card>`;
    this._applyResponsiveSize(this.getBoundingClientRect().width);
    this._bindEvents();
    if (scroll) this.shadowRoot.querySelector(".card-shell").scrollTop = scroll;
  }

  _loginButton(account) {
    if (!this._hass?.user?.is_admin || this._config.display_mode==="summary") return "";
    if (account && !account.login) {
      return account.reauth
        ? '<a class="account-settings" href="/config/integrations/integration/guotrace">前往裹迹重新认证 ›</a>'
        : this._accountSettings();
    }
    const id = account ? escapeHTML(accountId(account)) : "";
    return '<button type="button" class="gt-login" aria-haspopup="dialog" data-login-id="'+id+'">'+
      (account ? "查看登录方式" : "登录管理")+'</button>';
  }

  _loginPanel(id) {
    if (!this._hass?.user?.is_admin || this._config.display_mode==="summary") return "";
    const all = this._accounts();
    const current = id || this._activeAccount;
    const rows = all.filter(a=>current==="all" || accountId(a)===current)
      .sort((a,b)=>Number(Boolean(b.reauth))-Number(Boolean(a.reauth)));
    const status = {auth:"需重新登录",token_refresh:"令牌更新待重试",verify:"需官网验证",limited:"平台限流",network:"连接失败",failed:"同步失败",
      success:"同步正常",stale:"上次数据",partial:"部分同步",unknown:"等待同步"};
    const taobao = ["https://h5.m.taobao.com/mlapp/olist.html","淘宝订单","Cookie 优先 · 淘宝扫码实验",
      "打开淘宝订单 → 查看物流，选择 h5api.m.taobao.com 中返回包裹列表的请求。也可以留空 Cookie，选择尝试扫码。"];
    const help = {
      cainiao:taobao,taobao,
      jd:["https://order.jd.com/center/list.action","京东电脑版","电脑或手机网页版 · 可另设备用",
          "电脑端选 list.action 文档，手机网页选 orderlist_jdm.shtml。同账号的两端登录分开填写。订单页跳转时可用另一端读取国内订单，主登录保持不变。重新配置时备用栏留空会清除原备用。"],
      pdd:["https://mobile.yangkeduo.com/orders.html","拼多多订单","完整 Cookie 优先",
          "确认是本人的订单，选 orders.html 文档。仅令牌通常只能查驿站。官网有扫码入口时才可扫码，网页登录可能影响手机端的登录状态。"],
      xiaomi:["https://account.xiaomi.com/","小米账号","助手 Cookie 或实验扫码",
          "账号主页仅供核对。需小米助手同一次授权的身份和服务凭据。没有时可留空 Cookie，选择尝试扫码。"],
      fengchao:["https://www.fcbox.com/","丰巢官网","短信验证码",
          "点下方原账号，选择重新认证或重新配置。用本人收件手机号获取并填写验证码，无需复制 Cookie。"]
    };
    const blocks = rows.map(a=>{
      if(!Object.hasOwn(help,a.platform))return "";
      const [url,name,mode,guide]=help[a.platform], info=a.login||{};
      const jd=a.platform==="jd", state=info.state;
      const label=Object.hasOwn(status,state)?status[state]:"等待同步";
      const pauseAdvice={
        token_refresh:"请等待下次自动同步。若持续出现，请先在官网确认物流页能否打开，无需删账号或重复导入。",
        verify:"请先在官方应用或网站按提示完成验证。验证前请暂停手动刷新，不要反复导入 Cookie。恢复后若 HA 仍要求重新认证，请在原账号处理。",
        limited:"请等待平台解除限流，不要连续刷新或反复导入 Cookie。可稍后查看登录记录。"
      };
      const paired=["taobao","cainiao"].includes(a.platform);
      const pause=paired && ["verify","limited"].includes(info.extra_pause)?info.extra_pause:"";
      const reason=state==="verify"?"verify":pause||state;
      const pending=(paired || jd || a.platform==="pdd") && Object.hasOwn(pauseAdvice,reason);
      const advice=pending ? pauseAdvice[reason] : guide;
      const when=info.checked ? " · "+escapeHTML(formatDateTime(info.checked)) : "";
      const title=escapeHTML(this._accountLabel(a,all));
      const target="/config/integrations/integration/guotrace#config_entry="+encodeURIComponent(accountId(a));
      const link=(url,text)=>'<a target="_blank" rel="noreferrer noopener" href="'+url+'">'+text+' ↗</a>';
      const sources={mobile:"手机网页版",desktop:"电脑版",mobile_backup:"手机网页版（备用）",desktop_backup:"电脑版（备用）",hk_desktop:"香港站列表 · 国内详情（实验）"};
      const modeText=jd && info.kind ? '<p class="gt-jd-session">主登录 · '+(info.kind==="mobile"?"手机网页版":"电脑版")+
        (info.browser_profile?'<br>独立浏览器 · '+(info.browser_profile==="active"?"已启用":info.browser_profile==="unavailable"?"暂不可用":"未使用"):"")+
        (Object.prototype.hasOwnProperty.call(sources,info.read_source)?'<br>上次读取 · '+sources[info.read_source]:"")+
        ' · '+(info.details_only?"香港站列表 + 独立详情（实验）":info.hk_list?"已启用香港站实验读取":info.standby?"已配置备用，使用时复核":"未设备用")+
        (info.jd_last_switch?'<br>最近切换备用 · '+escapeHTML(formatDateTime(info.jd_last_switch)):"")+
        (info.jd_last_rotation?'<br>最近收到登录更新 · '+escapeHTML(formatDateTime(info.jd_last_rotation)):"")+'</p>' : "";
      return '<details '+(rows.length===1||a.reauth?"open":"")+'><summary>'+title+' · '+label+when+'</summary>'+
        (a.warning?'<p>'+escapeHTML(a.warning)+'</p>':'')+
        this._loginHistoryPanel(a)+
        (pause?'<p>已暂缓该账号的卡片刷新、单件查件和拼多多补查。正常同步安排不变。</p>':"")+
        '<strong>'+(pending?status[reason]:mode)+'</strong>'+modeText+
        (paired && info.cainiao_last_rotation?'<p>最近收到会话更新 · '+escapeHTML(formatDateTime(info.cainiao_last_rotation))+'</p>':"")+
        '<div class="gt-buttons">'+link(url,name)+(jd?link("https://trade.m.jd.com/order/orderlist_jdm.shtml","京东手机网页版"):"")+'</div>'+
        '<p>'+advice+'</p><a class="gt-target" href="'+target+'">'+
        (pending?"定位原账号":"定位原账号 → 重新认证或重新配置")+'</a></details>';
    }).join("");
    return '<div class="gt-desk gt-logins"><p>状态来自上次同步。切换同平台账号前，请在官网核对当前身份。登录更新由平台决定。</p>'+
      (blocks||'<p>暂无可管理的账号。</p>')+
      '<details><summary>怎样使用 Cookie 快捷登录？</summary><p>在自己的电脑打开官网并登录，按 F12 → 网络，刷新页面。点对应请求 → 标头 → 请求标头，复制 Cookie 的完整值。返回原账号，选择重新认证，或从菜单选择重新配置。仅在可信 HA 的集成表单填写，不要把凭据发给他人。</p></details>'+
      this._accountSettings()+'</div>';
  }

  _accountSettings() {
    return this._hass?.user?.is_admin
      ? '<a class="account-settings" href="/config/integrations/integration/guotrace">打开裹迹设置</a>'
      : "";
  }

  _warnings(notices, accounts) {
    const style = this._config.warning_style;
    if (style === "hidden" || !notices.length) return "";
    const hasHealth = !this._overview && this._config.show_tools;
    if (style==="hide_chromium" || (style==="auto" && hasHealth)) {
      notices=notices.filter(a=>!browserLimit(a));
      if (!notices.length) return "";
    }
    const rows = notices.map(a => `<div class="inline-warning" role="status">${escapeHTML(this._accountLabel(a, accounts))} · ${escapeHTML(a.warning || "数据不完整，请检查账号")}${a.unavailable || a.reauth ? " " + this._loginButton(a) : ""}</div>`).join("");
    if (style==="auto" && !hasHealth && notices.every(browserLimit)) {
      return `<details class="sync-notices browser-limits" data-key="browser-limits"><summary>${browserLimitSummary(notices)}</summary>${rows}</details>`;
    }
    if (style === "full" || (style !== "compact" && !this._overview)) return rows;
    return `<details class="sync-notices" data-key="sync-notices">
      <summary>${notices.length} 个账号需核对 · 部分数据可能未更新</summary>${rows}
    </details>`;
  }

  _render(preserve = false) {
    if (!this.shadowRoot) return;
    if (preserve && this._scrollTimer) {
      this._refreshAfterScroll = true;
      return;
    }
    this._refreshAfterScroll = false;
    this._nextExpiry = Infinity;
    // Fixed-height cards use one scroller for every section, including orders.
    const scroller = this._config.fixed_height ? ".card-shell" : ".parcel-scroll";
    const scroll = preserve ? this.shadowRoot.querySelector?.(scroller)?.scrollTop || 0 : 0;
    if (this._config.display_mode === "summary") {
      this._disposeMap();
      return this._renderSummary(scroll);
    }
    if (this._dialog?.open) {
      this._pendingRender = true;
      return;
    }
    if (!preserve) {
      this._page = 1;
      this._orderPages.clear();
    }
    this._disposeMap();
    const map = this._canMap && this._mapMode;
    const root = this.shadowRoot;
    const oldSearch = preserve && root.activeElement?.matches(".search") ? root.activeElement : null;
    const cursor = oldSearch?.selectionStart;
    const stripLeft = preserve ? root.querySelector?.(".status-strip")?.scrollLeft || 0 : 0;
    const expanded = new Map(preserve ? Array.from(root.querySelectorAll?.("details[data-key]") || [], d => [d.dataset.key, d.open]) : []);
    const keepHealth = preserve && root.querySelector?.(".health")?.open;
    this._applyVisualConfig();
    const accounts = this._menuAccounts();
    const selectedAccounts = this._accounts()
      .filter(a => this._activeAccount === "all" || this._activeAccount === accountId(a))
      .map(a => this._retainedOrders(a));
    const notices = selectedAccounts.filter(a => a.warning || a.partial || a.stale);
    const unreadable = notices.some(account =>
      account.unavailable || (account.platform === "jd" && account.partial && !account.counts?.total)
    ) && (this._activeAccount !== "all" || accounts.length === 1);
    if (this._carrier && !this._basePackages().some(p => normalizedText(p.carrier || p.company) === this._carrier)) this._carrier = "";
    const counts = this._statusCounts();
    const folded = this._overview && this._config.show_status_filter && this._activeStatus === "all" ? counts.delivered : 0;
    const visible = this._visiblePackages();
    const parcels = visible.slice(0, this._page * this._config.batch_size);
    const remaining = visible.length - parcels.length;
    const limited = !remaining && this._config.max_items > 0 && counts[this._activeStatus] - folded > visible.length;
    const groups = this._groups(parcels);
    const title = escapeHTML(this._config.title || "裹迹");
    // Orders without waybills have their own unit and do not inflate parcel counts.
    const pendingOrders = !this._followOnly && this._visibility === "all" && this._config.show_untracked_orders &&
      !this._carrier && (!this._config.statuses.length || this._config.statuses.includes("pending_shipment"))
      ? selectedAccounts.reduce((n, a) => n + (a.untracked_orders || []).filter(row =>
        row.kind === "pending_shipment" && (!this._query ||
          normalizedText(row.title).toLowerCase().includes(this._query.trim().toLowerCase()))).length, 0)
      : 0;
    const statusChips = Object.keys(STATUS_META)
      .filter(key => key === "all" || key === this._activeStatus ||
        !this._config.status_tabs.length || this._config.status_tabs.includes(key))
      .filter(key => key === "all" || key === this._activeStatus || counts[key] > 0 ||
        (key === "pending_shipment" && pendingOrders > 0) ||
        (!this._overview && !["unknown", "pending_shipment"].includes(key) &&
          (key !== "delivered" || this._config.show_completed) && !this._config.statuses.length))
      .map((key) => {
        const meta = STATUS_META[key];
        const selected = this._activeStatus === key;
        const label = key === "all" && this._overview ? "概览" : meta.label;
        const count = key === "pending_shipment" && pendingOrders
          ? (counts[key] ? counts[key] + " 件 + " : "") + pendingOrders + " 笔" : counts[key] || 0;
        const value = this._config.show_status_counts ? `<b>${unreadable ? "—" : count}</b>` : "";
        return `<button class="status-chip ${selected ? "selected" : ""}" data-status="${key}" aria-pressed="${selected}" type="button"><span class="chip-icon" aria-hidden="true">${meta.icon}</span><span>${label}</span>${value}</button>`;
      }).join("");
    const accountSelector = accounts.length > 1
      ? `<label class="account-select"><span class="sr-only">筛选账号</span><select aria-label="筛选账号"><option value="all" ${this._activeAccount === "all" ? "selected" : ""}>全部账号</option>${accounts.map((item) => {
          const id = accountId(item);
          return `<option value="${escapeHTML(id)}" ${this._activeAccount === id ? "selected" : ""}>${escapeHTML(this._accountLabel(item, accounts, true))}${item.unavailable ? "（未同步）" : ""}</option>`;
        }).join("")}</select></label>`
      : accounts.length === 1 && this._config.show_account
        ? `<span class="single-account">${escapeHTML(accountName(accounts[0]))}</span>`
        : "";
    const orders = !this._followOnly && this._visibility === "all" ? this._renderUntrackedOrders(selectedAccounts) : "";
    const noWaybill = !this._followOnly && this._visibility === "all" && selectedAccounts.length === 1 && Number(selectedAccounts[0].order_summary?.without_tracking);
    const noParcel = !counts.all && !this._query && !this._carrier && noWaybill && !orders &&
      this._activeStatus === "all" && !this._config.statuses.length && selectedAccounts[0].platform === "jd"
      ? `<div class="quiet">京东已同步 ${noWaybill} 笔无运单号订单，未计入包裹。</div>` : "";
    const body = this._error && !this._loaded
      ? this._renderError()
      : parcels.length
        ? groups.map((group) => this._renderGroup(group)).join("")
        : noParcel || (unreadable || orders ? "" : folded ? '<div class="quiet">暂时没有待处理的包裹</div>' : this._renderEmpty());
    const cardClasses = [
      "guotrace",
      this._overview ? "overview" : "full",
      this._config.fixed_height ? "fixed-height" :
        this._config.card_height ? `scroll-${this._config.scroll_mode}` : "scroll-page",
      this._config.density,
      `layout-${this._config.layout}`,
      `columns-${this._config.columns}`,
      `image-${this._config.image_position}`,
      `fit-${this._config.image_fit}`,
      `filter-${this._config.status_filter_style}`,
      this._config.event_lines === 0 ? "events-unlimited" : "",
      this._config.show_group_heading ? "with-group-heading" : "without-group-heading",
    ].filter(Boolean).join(" ");
    const header = this._header(title, accountSelector);
    const statusNavigation = this._config.show_status_filter
      ? `<nav class="status-strip" aria-label="包裹状态筛选">${statusChips}</nav>`
      : "";
    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card class="${escapeHTML(cardClasses)}" aria-label="${title}包裹卡片">
        <div class="card-shell" ${this._shellAttributes()}>
          ${header}
          ${this._tools(selectedAccounts)}
          ${this._managementBar(visible)}
          ${this._visibilityFilter()}
          ${statusNavigation}
          ${this._warnings(notices, accounts)}
          ${map ? "" : orders}
          ${this._error && this._loaded ? `<div class="inline-warning" role="status">同步暂时失败：${escapeHTML(this._error)}，以下为上次数据。</div>` : ""}
          ${map ? '<div class="gt-map-layout">' + this._mapShell() : ""}
          <main class="parcel-scroll" aria-busy="${this._loading}">
            ${this._loading && !this._loaded ? this._renderSkeletons() : body}
            ${remaining ? `<button class="more-parcels" type="button">继续显示 ${Math.min(this._config.batch_size, remaining)} 件 · 还剩 ${remaining} 件</button>` : ""}
          </main>
          ${map ? "</div>" + orders : ""}
          ${this._overview && this._config.show_overview_footer ? `<footer class="overview-foot">
            ${folded ? `<button type="button" class="history-link">已完成 ${folded} 件 · 展开</button>` : `<span>${this._activeStatus === "all" ? "" : "已按状态筛选"}</span>`}
            <a href="/guotrace-packages/packages">查看全部 ›</a>
          </footer>` : ""}
          ${this._config.show_limit_note && this._loaded && limited ? `<footer class="limit-note">已显示前 ${this._config.max_items} 件，可在卡片设置中调整</footer>` : ""}
        </div>
      </ha-card>`;
    this._applyResponsiveSize(this.getBoundingClientRect().width);
    const ordered = groups.flatMap(group => group.parcels);
    this._bindEvents(ordered);
    if (map && this._loaded) this._mountMap(visible, ordered);
    if (preserve && root.querySelector) {
      const list = root.querySelector(scroller);
      const strip = root.querySelector(".status-strip");
      if (keepHealth && root.querySelector(".health")) root.querySelector(".health").open = true;
      for (const d of root.querySelectorAll("details[data-key]")) if (expanded.has(d.dataset.key)) d.open = expanded.get(d.dataset.key);
      if (list) list.scrollTop = scroll;
      if (strip) strip.scrollLeft = stripLeft;
      if (oldSearch) {
        const next = root.querySelector(".search");
        next?.focus({preventScroll:true});
        next?.setSelectionRange(cursor, cursor);
      }
    }
  }

  _renderUntrackedOrders(accounts) {
    if (!this._config.show_untracked_orders || !["all", "pending_shipment"].includes(this._activeStatus) || this._carrier) return "";
    return accounts.flatMap(a => {
      const list = Array.isArray(a.untracked_orders) ? a.untracked_orders : [];
      return [true, false].map(pending => ({
        ...a, untracked_orders: list.filter(o => (o.kind === "pending_shipment") === pending)
      })).filter(group => group.untracked_orders.length);
    }).map(account => {
      const id = accountId(account);
      if (this._activeAccount !== "all" && this._activeAccount !== id) return "";
      if (this._config.entry_ids.length && !this._config.entry_ids.includes(id)) return "";
      const list = Array.isArray(account.untracked_orders) ? account.untracked_orders : [];
      const rows = list.filter(row => {
        if (this._query && !normalizedText(row.title).toLowerCase().includes(this._query.trim().toLowerCase())) return false;
        if (row.kind === "pending_shipment") return !this._config.statuses.length || this._config.statuses.includes("pending_shipment");
        if (this._activeStatus !== "all") return false;
        if (!this._config.statuses.length) return true;
        const complete = COMPLETED_ORDERS.has(normalizedText(row.status));
        return this._config.statuses.includes(complete ? "delivered" : "unknown");
      });
      if (!rows.length) return "";
      const pending = rows.every(row => row.kind === "pending_shipment");
      const seller = rows.every(row => row.source === "taobao") ? "淘宝" : PLATFORM_NAMES[account.platform] || "平台";
      const label = rows.some(r => r.account_scope === "linked") ? "关联号码" :
        rows.some(r => r.account_scope === "uncertain") ? "待确认" :
        this._config.show_account ? accountName(account) : seller;
      const description = pending
        ? `${["淘宝", "拼多多"].includes(seller) && !label.includes(seller) ? seller : ""}待发货 · ${rows.length} 笔`
        : `${rows.length} 笔订单未提供运单号`;
      const open = Boolean(this._query) || this._activeStatus === "pending_shipment" ||
        (pending ? this._config.expand_pending_orders :
          account.platform !== "pdd" && !this._overview && (this._activeAccount === id || accounts.length === 1));
      const key = `order-${id}${pending ? "" : "-history"}`;
      const count = (this._orderPages.get(key) || 1) * this._config.order_batch_size;
      return `<details class="order-note" data-key="${escapeHTML(key)}" ${open ? "open" : ""}>
        <summary>${escapeHTML(label)} · ${description}</summary>
        <div class="order-items">${rows.slice(0, count).map(row => {
          const image = this._config.show_images && safeImageURL(row.image_url);
          return `<div class="order-item">
            ${image ? `<img loading="lazy" referrerpolicy="no-referrer" src="${escapeHTML(image)}" alt="">` : ""}
            <div>${this._config.show_title ? `<strong>${escapeHTML(row.title || seller + "订单")}</strong>` : ""}
            <small>${escapeHTML(row.status)}${this._config.show_latest_time ? " · " + escapeHTML((pending || row.kind === "order" ? formatDateTime(row.date) : row.date) || "下单时间未提供") : ""}</small></div>
            ${row.visibility_id && !this._overview && this._hass?.user?.is_admin
              ? `<button type="button" data-hide-order="${escapeHTML(row.visibility_id)}">隐藏</button>` : ""}
          </div>`;
        }).join("")}</div>
        ${count < rows.length ? `<button type="button" class="more-orders">继续显示 · 还剩 ${rows.length - count} 笔</button>` : ""}
        ${this._config.show_order_hint ? "<small>这些订单未计入包裹数量。</small>" : ""}
      </details>`;
    }).join("");
  }

  _renderGroup(group) {
    const status = this._config.group_by === "status" ? group.key : "all";
    const meta = STATUS_META[status] || STATUS_META.all;
    const heading = this._config.show_group_heading
      ? `<div class="group-heading" id="group-${escapeHTML(group.key)}"><span class="group-dot" aria-hidden="true">${meta.icon}</span><h3>${escapeHTML(group.label)}</h3><b>${group.parcels.length}</b></div>`
      : "";
    return `<section class="parcel-group status-${escapeHTML(status)}" ${heading ? `aria-labelledby="group-${escapeHTML(group.key)}"` : ""}>
      ${heading}
      <div class="parcel-grid">${group.parcels.map(parcel => this._renderParcel(parcel)).join("")}</div>
    </section>`;
  }

  _usesNoteTitle(parcel) {
    return this._notesEnabled && parcel.note_mode === "replace" && !!normalizedText(parcel.note);
  }

  _parcelTitle(parcel) {
    if (this._usesNoteTitle(parcel)) return normalizedText(parcel.note);
    return normalizedText(parcel.title || parcel.item_title || parcel.goods_name) || "快递包裹";
  }

  _renderParcel(parcel, detail = false) {
    const status = canonicalStatus(parcel);
    const meta = STATUS_META[status] || STATUS_META.unknown;
    const title = this._parcelTitle(parcel);
    const carrier = normalizedText(parcel.carrier || parcel.company || parcel.company_name);
    const latest = eventText(parcel.latest_event || parcel.latest || parcel.raw_status) || "等待物流更新";
    const location = normalizedText(parcel.latest_location || parcel.location);
    const collected = parcel.canonical_status === "picked_up";
    const signed = status === "delivered" && !collected && timestamp(parcel.signed_time) > 0;
    const statusLabel = parcel.manual_collection_at ? "手动已取" : collected ? "已取件" : signed ? "已签收" : meta.label;
    const latestTime = parcelTime(parcel);
    const timeLabel = parcel.manual_collection_at ? "手动标记时间" : signed ? "签收时间" : "物流更新时间";
    const eta = this._config.show_eta ? arrivalLabel(parcel) : "";
    const station = this._stationName(parcel);
    const pickupCode = normalizedText(parcel.pickup_code);
    const account = normalizedText(parcel.account_name || parcel.account || parcel.account_alias);
    const platform = PLATFORM_NAMES[normalizedText(parcel.source)] || normalizedText(parcel.source);
    const tracking = normalizedText(parcel.tracking_number || parcel.mail_no || parcel.mail);
    const masked = normalizedText(parcel.masked_tracking_number) || maskTracking(tracking);
    const image = safeImageURL(parcel.image_url || parcel.product_image || parcel.product_image_url);
    const displayTracking = this._config.show_tracking
      ? (this._config.show_tracking_number ? tracking : masked)
      : "";
    const eventCount = Array.isArray(parcel.timeline) ? parcel.timeline.length : 0;
    const thumbnail = image
      ? `<img src="${escapeHTML(image)}" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="">`
      : PARCEL_PLACEHOLDER;
    const imageBlock = this._config.show_images
      ? `<div class="parcel-image" aria-hidden="true">${thumbnail}</div>`
      : "";
    const sources = linkedIds(parcel).size;
    const badge = this._activeAccount === "all" && sources > 1 ? sources + " 个账号可见" :
      parcel.account_scope === "linked" ? "关联号码" : parcel.account_scope === "uncertain" ? "待确认" :
      parcel.account_scope === "direct" ? account : this._isShared(parcel) ? account + " · 多账号可见" : account;
    const accountBadge = this._config.show_account && badge ? `<span class="meta-pill account-pill">${escapeHTML(badge)}</span>` : "";
    const platformBadge = this._config.show_platform && platform ? `<span class="meta-pill platform-pill">${escapeHTML(platform)}</span>` : "";
    const carrierBadge = this._config.show_carrier && carrier ? `<span class="carrier">${escapeHTML(carrier)}</span>` : "";
    const trackingBadge = displayTracking ? `<span class="meta-pill tracking-pill">${escapeHTML(displayTracking)}</span>` : "";
    const metaRow = carrierBadge || platformBadge || accountBadge || trackingBadge
      ? `<div class="meta-row">${carrierBadge}${platformBadge}${accountBadge}${trackingBadge}</div>`
      : "";
    const etaLine = eta ? `<div class="eta"><strong>${escapeHTML(eta)}</strong></div>` : "";
    const next = normalizedText(parcel.next_station_eta);
    const nextEta = this._config.show_eta && next && status === "in_transit"
      ? `<div class="eta">${escapeHTML(/下一站|分拨|转运|中转/.test(next) ? next : "预计到下一站 " + formatDateTime(next))}</div>` : "";
    const latestTimeBlock = this._config.show_latest_time && latestTime
      ? `<time class="latest-time" datetime="${new Date(latestTime).toISOString()}" title="${timeLabel} ${escapeHTML(new Date(latestTime).toLocaleString("zh-CN", {hour12:false}))}">${escapeHTML(formatDateTime(latestTime))}</time>`
      : "";
    const waiting = status === "ready_for_pickup";
    const pickup = this._config.show_pickup && (waiting || (station && !["delivered", "exception"].includes(status)))
      ? `<div class="pickup"><span class="pickup-icon" aria-hidden="true">⌂</span><span>${station ? escapeHTML(station) : "待取包裹"}</span>${waiting && pickupCode ? `<button class="copy-pickup" type="button" aria-label="取件码 ${escapeHTML(pickupCode)}" title="复制取件码"><strong>${escapeHTML(pickupCode)}</strong></button>` : waiting ? `<small>${pickupHint(parcel)}</small>` : ""}</div>`
      : "";
    const latestEvent = this._config.show_event
      ? `<p class="latest-event">${escapeHTML(latest)}${this._config.show_location && location ? `<small>${escapeHTML(location)}</small>` : ""}</p>`
      : "";
    const timelineBlock = !detail && this._config.show_timeline
      ? `<button type="button" class="timeline-open" aria-haspopup="dialog">
          ${eventCount > 1 ? "查看完整物流轨迹" : "查看物流信息"}
          ${eventCount ? `<small>${eventCount} 条</small>` : ""}<span aria-hidden="true">›</span>
        </button>`
      : "";
    // The full-card dialog button overlays the photo and title in list mode.
    // In map mode use the real location button for mouse, touch and keyboard.
    const canOpen = !detail && !this._mapMode && this._config.show_details;
    const reason = status === "exception" || status === "unknown";
    const hint = reason && this._config.show_event && !parcel.latest_event
      ? `<p class="reason">${status === "exception" ? "平台标记为异常" : "平台状态尚未识别"}，请在官方应用核对。</p>` : "";
    return `<article class="parcel status-${status}">
      ${canOpen ? `<button type="button" class="parcel-open" aria-haspopup="dialog" aria-label="查看详情${this._config.show_title ? " · " + escapeHTML(title) : ""}"></button>` : ""}
      ${imageBlock}
      <div class="parcel-content">
        <div class="parcel-title-row">${this._config.show_parcel_status ? `<span class="status-label"><i aria-hidden="true">${meta.icon}</i>${statusLabel}</span>` : ""}${etaLine}${latestTimeBlock}${detail ? "" : this._followStar(parcel)}</div>
        ${this._config.show_title ? `<h4>${escapeHTML(title)}</h4>` : ""}
        ${!detail && this._notesEnabled && parcel.note && !this._usesNoteTitle(parcel)
          ? `<p class="parcel-note"><b>备注</b>${escapeHTML(parcel.note)}</p>` : ""}
        ${metaRow}
        ${nextEta}
        ${latestEvent}
        ${hint}
        ${pickup}
        ${timelineBlock}
        ${this._mapMode && !detail ? '<button type="button" class="gt-locate" disabled>定位中…</button>' : ""}
      </div>
    </article>`;
  }

  _renderError() {
    return `<section class="message-state error-state" role="alert"><div aria-hidden="true">!</div><h3>暂时无法读取包裹</h3><p>${escapeHTML(this._error)}</p><button class="retry" type="button">重新加载</button></section>`;
  }

  _renderEmpty() {
    if (this._loaded && !this._accounts().length && this._hass?.user?.is_admin) {
      return `<div class="quiet">暂无可用账号。请添加账号，或从原账号菜单点「重新配置」。 ${this._accountSettings()}</div>`;
    }
    if (this._loaded && this._activeAccount !== "all" && !this._accounts().length) {
      return '<div class="quiet">当前账号暂无可用数据，请检查账号状态或切换账号。</div>';
    }
    if (this._query || this._carrier) return '<div class="quiet">没有匹配的包裹，请更换关键词或快递公司。</div>';
    if (this._followOnly) return '<div class="quiet">当前筛选下没有已关注的包裹。再点「只看已关注」退出筛选，可点 ☆ 关注快递。</div>';
    if (this._overview) return `<div class="quiet">${escapeHTML(this._config.empty_text)}</div>`;
    return `<section class="message-state empty-state"><div aria-hidden="true">📦</div><h3>${escapeHTML(this._config.empty_text)}</h3><p>可以切换状态或账号筛选，也可以手动刷新。</p></section>`;
  }

  _renderSkeletons() {
    return `<div class="skeleton-list" aria-label="正在加载包裹">${Array.from({ length: 3 }, () => `<div class="skeleton"><i></i><span><b></b><b></b><b></b></span></div>`).join("")}</div>`;
  }

  _closeDetails() {
    this._pendingRender = false;
    this._dialog?.close();
    this._dialog?.remove();
    this._dialog = null;
  }

  get _canMap() {
    return !this._overview && this._config.display_mode !== "summary" &&
      this._config.show_map && this._config.show_location;
  }

  _disposeMap() {
    this._mapHandle?.dispose();
    this._mapHandle = null;
    this._mapToken = null;
  }

  _mapShell() {
    return `<section class="gt-map" aria-label="包裹地图">
      <header><strong>包裹地图</strong><span class="gt-map-count" role="status">正在载入本地地图…</span></header>
      <div class="gt-map-stage">
        <canvas aria-label="城市轨迹示意图，可通过包裹卡片的城市按钮定位"></canvas>
        <div class="gt-map-pins"></div>
        <div class="gt-map-empty" role="status" hidden>这件包裹暂无定位</div>
        <div class="gt-map-preview" role="tooltip" hidden></div>
        <div class="gt-zoom">
          <button type="button" aria-label="放大地图" data-zoom="in">＋</button>
          <button type="button" aria-label="缩小地图" data-zoom="out">−</button>
          <button type="button" aria-label="显示所有路线" data-zoom="fit">⌖</button>
        </div>
        <small class="gt-atlas">Natural Earth · city-geo</small>
      </div>
      <div class="gt-map-key" hidden><span>扫描节点</span><span>计划方向</span>城市示意 · 非实时定位</div>
      <div class="gt-map-info" aria-live="polite"></div>
    </section>`;
  }

  async _mountMap(visible, ordered) {
    const root = this.shadowRoot;
    const box = root.querySelector?.(".gt-map");
    if (!box) return;
    const token = this._mapToken = {};
    const current = () => this._mapToken === token && box.isConnected;
    const nodes = root.querySelectorAll(".parcel-scroll .parcel");
    const rendered = new Map(ordered.map((p,i) => [p,nodes[i]]));
    const records = visible.map((parcel,index) => ({
      parcel, index, node:rendered.get(parcel),
      id:(parcel.entry_id || parcel.account_id || "") + "/" + (parcel.parcel_id || "local-" + index),
      title:this._config.show_title ? this._parcelTitle(parcel) : "包裹 " + (index+1),
      image:this._config.show_images ? safeImageURL(parcel.image_url || parcel.product_image || parcel.product_image_url) : "",
      status:this._config.show_parcel_status ? STATUS_META[canonicalStatus(parcel)]?.label : "",
      carrier:this._config.show_carrier ? normalizedText(parcel.carrier || parcel.company || parcel.company_name) : "",
      updated:this._config.show_latest_time && parcelTime(parcel) ? formatDateTime(parcelTime(parcel)) : "",
      eta:this._config.show_eta ? arrivalLabel(parcel) : "",
    }));
    const list = root.querySelector(".parcel-scroll");
    const reveal = row => {
      if (!current()) return;
      if (!row.node) {
        this._page = Math.ceil((row.index+1) / this._config.batch_size);
        this._revealAfterMount = row.id;
        this._render(true);
      } else if (list.scrollHeight > list.clientHeight + 1) {
        list.scrollTop += row.node.getBoundingClientRect().top - list.getBoundingClientRect().top - 8;
      }
    };
    try {
      const {mountMap} = await import("/guotrace/guotrace-map.js?v=" + CARD_VERSION);
      if (!current()) return;
      const handle = await mountMap(box, records, {
        version:CARD_VERSION, current, timestamp, reveal, theme:this._mapTheme, selected:this._mapSelection, size:this._config.map_image_size,
        dark:this._hass?.themes?.darkMode ?? window.matchMedia?.("(prefers-color-scheme: dark)").matches,
        save:id=>{ if (current()) this._mapSelection = id; },
        details:this._config.show_details || this._config.show_timeline ? p=>this._openDetails(p) : null,
      });
      if (!current()) { handle?.dispose(); return; }
      this._mapHandle = handle;
      const pending = records.find(r=>r.id===this._revealAfterMount);
      this._revealAfterMount = null;
      if (pending?.node) reveal(pending);
    } catch {
      if (!current()) return;
      box.querySelector(".gt-map-count").textContent = "地图载入失败";
      box.querySelector(".gt-map-info").textContent = "可继续查看包裹。请检查裹迹安装文件并刷新页面。";
      box.querySelectorAll("button").forEach(b=>b.disabled=true);
      nodes.forEach(node=>node.querySelector(".gt-locate")?.remove());
    }
  }
  _stationName(parcel) {
    const station = normalizedText(parcel.pickup_station || parcel.station);
    const found = (this._payload.station_aliases || []).find(a => station && station.includes(a.keyword));
    return found ? found.label + " · " + station : station;
  }

  _toolsStats() {
    const all = this._accountFilteredPackages();
    const waiting = all.filter(p=>canonicalStatus(p)==="ready_for_pickup");
    const days = Array.from({length:7},(_,i)=>{const d=new Date();d.setDate(d.getDate()+i-6);return d;});
    const bins = new Map(days.map(d=>[dayKey(d),0]));
    const stations = new Map(), hours = Array(24).fill(0);
    for(const p of all) {
      // Count at most one observed arrival per parcel, never its order time.
      if (this._config.show_timeline && this._config.show_pickup && Array.isArray(p.timeline)) {
        const times = p.timeline.filter(e=>e && /(?:已到达|已到|已放入|已存入|已入库|已投放|已送至).{0,36}(?:驿站|自提点|自提柜|快递柜|代收点|快递超市)/.test(e.text)
          && !/预计|即将|尚未|未到|将于/.test(e.text)).map(e=>timestamp(e.time)).filter(t=>t>0 && t<=Date.now());
        if(times.length)hours[new Date(Math.min(...times)).getHours()]++;
      }
      if (canonicalStatus(p)==="delivered" && parcelTime(p)) {
        const k=dayKey(parcelTime(p));
        if (bins.has(k)) bins.set(k,bins.get(k)+1);
      }
      const name=this._config.show_pickup && this._stationName(p);
      if(name) stations.set(name,(stations.get(name)||0)+1);
    }
    const series=[...bins.values()], max=Math.max(1,...series);
    const counters=[[all.length,"已筛选"],[waiting.length,"待取件"],[series.reduce((a,b)=>a+b,0),"近 7 天完成"]];
    const peak=hours.indexOf(Math.max(...hours));
    const arrivals=hours.reduce((a,b)=>a+b,0);
    const top=[...stations].sort((a,b)=>b[1]-a[1]).slice(0,6);
    return `<div class="gt-metrics">${counters.map(([n,label])=>`<div><b>${n}</b>${label}</div>`).join("")}</div>
      <h4>近七天完成的包裹</h4><div class="gt-chart">${days.map((d,i)=>`<div><b>${series[i]}</b><i style="height:${Math.round(74*series[i]/max)+2}px"></i><small>${i===6?"今天":(d.getMonth()+1)+"/"+d.getDate()}</small></div>`).join("")}</div>
      <p>按当前账号、搜索条件和保留天数统计，含手动标记已取的包裹。仅统计有时间记录的完成件，个人补录另列。</p>
      ${arrivals?`<h4>到站时段</h4><p>${arrivals} 件有明确入站记录，最多在 ${peak}:00 至 ${peak+1}:00 到站（${hours[peak]} 件）。按设备当地时间统计，每件只计首次到站。</p>`:""}
      ${top.length?`<h4>常用驿站</h4>${top.map(([name,n])=>`<div class="gt-line"><span>${escapeHTML(name)}</span><b>${n} 件</b></div>`).join("")}`:""}`;
  }

  _loginHistoryPanel(account) {
    if(!this._hass?.user?.is_admin || this._config.display_mode==="summary")return "";
    const h=loginHistory(account);
    if(!h)return "";
    const stats=h.stats.map(s=>'<div class="gt-line"><span>'+LOGIN_RESULTS[s.name]+
        '<small>最近发生 · '+loginAge(s.ago)+'</small></span><b>'+s.count+' 次</b></div>').join("");
    const rows=h.events.map(e=>'<div class="gt-line"><span>'+LOGIN_STAGES[e.stage]+' · '+LOGIN_RESULTS[e.outcome]+
        '<small>'+loginAge(e.ago)+'</small></span>'+(e.count>1?'<b>连续 '+e.count+' 次</b>':"")+'</div>').join("");
    return '<details class="gt-login-history"><summary>登录记录 · 最近 7 天</summary>'+
        (h.memory?'<p role="status">本次仅在内存记录，重启后可能丢失。</p>':"")+
        '<p>以最新记录为起点倒推。保存字段变化只表明本地数据更新，不能推断登录有效期。</p>'+
        (h.recovery?'<p>临时更新失败后，有 '+h.recovery.count+' 次未重新认证就恢复同步。最近一次间隔约 '+h.recovery.minutes+' 分钟。</p>':"")+
        (h.expiry!==null?'<p>最近一次从重新配置成功到平台报告会话过期，间隔约 '+h.expiry+' 分钟。</p>':"")+
        (h.jdLogin!==null?'<p>最近一次从重新配置成功到京东要求登录，间隔约 '+h.jdLogin+' 分钟。该间隔无法说明退出原因。</p>':"")+
        (account.platform==="jd" && h.events[0].outcome==="jd_account_mismatch" ?
          '<p>请在京东官网核对当前账号。主登录和备用登录必须属于同一京东账号。</p>':"")+
        stats+'<h4>最近变化</h4>'+rows+'</details>';
  }

  _feedbackLog(account, includeCounts = false) {
    if (!this._hass?.user?.is_admin || this._config.display_mode === "summary" || !account) return "";
    // Build a fresh report from a closed list of fields. Never serialize the account or raw errors.
    const code = (value, allowed) => allowed.includes(value) ? value : "unknown";
    const version = value => typeof value === "string" && /^\d{1,4}\.\d{1,2}\.\d{1,3}$/.test(value) ? value : "unknown";
    const number = (value, max) => Number.isInteger(value) && value >= 0 && value <= max ? value : "-";
    const outcomes = ["auth","token_refresh","verify","limited","network","stale","success","partial","failed"];
    const login = account.login || {};
    const platform = code(account.platform, ["jd","taobao","cainiao","pdd","fengchao","xiaomi"]);
    const lines = [
      "裹迹反馈日志 · 单账号",
      `集成 ${version(login.version)} · 卡片 ${CARD_VERSION} · HA ${version(this._hass.config?.version)}`,
      `平台 ${platform} · 同步 ${code(login.state, outcomes)}`,
    ];
    if (platform === "pdd") lines.push(pddSyncText(account));
    if (platform === "jd") {
      const reason = code(login.order_state, ["international_redirect","list_incomplete","renderer_unavailable","page_unreadable",
        "mobile_no_waybill","no_waybill","orders","empty","partial","verification","hk_incomplete",
        "hk_list_login","hk_detail_login","hk_detail_redirect","hk_no_waybill"]);
      const source = code(login.read_source, ["desktop","mobile","mobile_backup","desktop_backup","hk_desktop"]);
      lines.push(`京东网页 ${code(login.kind, ["mobile","desktop"])} · 订单状态 ${reason} · 读取来源 ${source}`);
    }
    const history=loginHistory(account);
    if(history){
      lines.push("登录记录 · 最长 7 天 · 相对最近一条的分钟数",
        "覆盖 "+history.minutes+" 分钟"+(history.memory?" · 仅内存":""));
      if(history.recovery)lines.push("未重新认证即恢复 "+history.recovery.count+" 次，最近间隔 "+history.recovery.minutes+" 分钟");
      if(history.expiry!==null)lines.push("重新配置到报告过期 "+history.expiry+" 分钟");
      if(history.jdLogin!==null)lines.push("重新配置到京东要求登录 "+history.jdLogin+" 分钟");
      lines.push(
        "类别 / 次数 / 距最近一条(min)");
      for(const item of history.stats)lines.push([item.name,item.count,item.ago].join(" / "));
      lines.push("距最近一条(min) / 环节 / 结果 / 连续次数");
      for(const e of history.events)lines.push([e.ago,e.stage,e.outcome,e.count].join(" / "));
    }
    const records = Array.isArray(account.sync_log) ? account.sync_log.slice(0,16) : [];
    if (!records.length) lines.push("暂无同步记录");
    else {
      lines.push("最近同步（从新到旧）", "序号 / 结果 / 耗时(ms) / 周期(min)" + (includeCounts ? " / 件数 / 有码件数" : ""));
      records.forEach((item,i) => {
        const fields = [i+1, code(item?.outcome, outcomes), number(item?.duration_ms, 3600000), number(item?.interval, 1440)];
        if (includeCounts === true) fields.push(number(item?.total, 999999),number(item?.tickets, 999999));
        lines.push(fields.join(" / "));
      });
    }
    return lines.join("\n");
  }

  async _feedbackAction(button) {
    if (!this._hass?.user?.is_admin || this._config.display_mode === "summary") return;
    const box = button.closest(".gt-feedback");
    const preview = box?.querySelector("textarea"), tip = box?.querySelector("[role=status]");
    if (!preview || !tip) return;
    const action = button.dataset.report;
    if (action === "counts") {
      const include = button.getAttribute("aria-pressed") !== "true";
      button.setAttribute("aria-pressed",String(include));
      preview.value = include ? preview.dataset.withCounts : preview.defaultValue;
      tip.textContent = include ? "已加入每次同步的件数和有码件数。" : "已移除件数。";
      return;
    }
    if (action === "copy") {
      try {
        await navigator.clipboard.writeText(preview.value);
        tip.textContent = "已复制，请检查后按需粘贴到反馈中。";
      } catch {
        preview.focus();
        preview.select();
        tip.textContent = "请手动复制已选中的文字，或下载文本。";
      }
    } else if (action === "download") {
      try {
        const link = document.createElement("a");
        link.download = "GuoTrace-feedback.txt";
        link.href = URL.createObjectURL(new Blob([preview.value], {type:"text/plain;charset=utf-8"}));
        box.append(link);
        try { link.click(); } finally {
          link.remove();
          setTimeout(() => URL.revokeObjectURL(link.href), 30000);
        }
        tip.textContent = "已请求下载。若应用未保存文件，可点复制。";
      } catch {
        tip.textContent = "此设备无法下载，请点复制。";
      }
    }
  }

  _syncPanel() {
    if (!this._hass?.user?.is_admin || this._config.display_mode === "summary") return "";
    const labels={auth:"需重新登录",token_refresh:"令牌更新待重试",verify:"需官网验证",limited:"平台限流",network:"连接失败",stale:"保留上次结果",success:"已同步",partial:"部分同步",failed:"同步失败"};
    const accounts=this._accounts().filter(a=>this._activeAccount==="all"||accountId(a)===this._activeAccount);
    const logs=accounts.map(a=>{
      const items=a.sync_log || [];
      return `<details><summary>${escapeHTML(this._accountLabel(a,accounts))} · ${labels[items[0]?.outcome] || labels[a.login?.state] || "暂无记录"}</summary>
      ${this._loginHistoryPanel(a)}
      ${items.map(l=>`<div class="gt-line"><span>${escapeHTML(formatDateTime(l.at))} · ${labels[l.outcome]||"未完成"}<small>${Number(l.duration_ms)} ms · 间隔 ${Number(l.interval)} 分钟</small></span>${l.total==null?"":`<b>${Number(l.total)} 件 · ${Number(l.tickets)} 个码</b>`}</div>`).join("")}
      <details class="gt-feedback"><summary>预览反馈日志（可选）</summary>
        <p>仅此账号，默认不含件数、账号名、单号、取件码和登录信息。请核对下方文字，复制或下载后自行决定是否分享。</p>
        <button type="button" data-report="counts" aria-pressed="false">附带件数和有码件数</button>
        <textarea readonly rows="8" aria-label="反馈日志预览" spellcheck="false" data-with-counts="${escapeHTML(this._feedbackLog(a,true))}">${escapeHTML(this._feedbackLog(a))}</textarea>
        <div class="gt-buttons"><button type="button" class="gt-main" data-report="copy">复制日志</button>
          <button type="button" data-report="download">下载 TXT</button></div>
        <small role="status">仅在本机生成，不会自动上传。</small>
      </details>
      </details>`;
    }).join("");
    return `<p>登录记录按账号保留最多 7 天。本次加载后另显示最近 16 次同步汇总，不含登录资料和单号。后台分页前的件数与最终列表可能不同。</p>${logs||"暂无同步记录"}
    <p>卡片 v${CARD_VERSION} · <a target="_blank" rel="noopener noreferrer" href="https://github.com/bilezhou/homeassistant-guotrace/blob/main/CHANGELOG.md">查看更新日志</a></p>`;
  }

  _openPersonalTracker(number) {
    if (!this._config.show_tracking || typeof number!=="string" ||
        !/^(?:[0-9]{8,40}|(?=[A-Z0-9-]*[0-9])[A-Z][A-Z0-9-]{7,47})$/.test(number)) return;
    if (!window.confirm("打开 17TRACK 查询这件快递？完整运单号会发给该第三方网站，并可能留在浏览器历史记录中。")) return;
    // Only construct the external URL after confirmation. Never prefetch personal numbers.
    const link=document.createElement("a");
    link.href="https://t.17track.net/zh-cn?nums="+encodeURIComponent(number)+"&fc=0";
    link.target="_blank";
    link.rel="noopener noreferrer";
    link.click();
  }

  async _copyPersonalNumber(number, button) {
    if(!number || !this._config.show_tracking)return false;
    try {
      if(navigator.clipboard?.writeText){
        await navigator.clipboard.writeText(number);
        return true;
      }
    } catch { /* Local HTTP dashboards may only support selection-based copying. */ }
    if(!button.isConnected)return false;
    const field=document.createElement("input");
    field.readOnly=true;
    field.value=number;
    field.style.cssText="position:fixed;left:-10000px;top:0;opacity:0";
    button.after(field);
    try {
      field.focus({preventScroll:true});
      field.select();
      return !!document.execCommand("copy");
    } catch { return false; }
    finally {field.remove();button.focus({preventScroll:true});}
  }

  _personalPanel(state, editing, full=this._config.show_tracking_number) {
    const e=editing || {};
    const provider=state.courier?.provider;
    const canQuery=this._hass?.user?.is_admin && this._config.show_timeline && Object.hasOwn(COURIER_APIS,provider);
    const cards=state.items.slice().sort((a,b)=>Number(a.done)-Number(b.done)).map((x)=>{
      const title=x.label||(x.ticket?"补录包裹":"个人运单"), station=this._stationName({pickup_station:x.station});
      const tracking=this._config.show_tracking && x.tracking;
      const info=[escapeHTML(station||""),tracking && '<span class="gt-waybill">'+
        escapeHTML(full?tracking:maskTracking(tracking))+'</span>'].filter(Boolean).join(" · ");
      const actions=tracking?'<button type="button" data-op="copy-number" title="复制完整运单号">复制单号</button>'+
        '<button type="button" data-op="open-tracker">去 17TRACK 查件 ↗</button>':"";
      const ticket=x.ticket?`<button type="button" class="copy-pickup" title="复制取件码"><strong>${escapeHTML(x.ticket)}</strong></button>`:"未填取件码";
      const query=canQuery && !x.done && x.tracking && x.tracking.length<=40
        ? `<details class="gt-lookup"><summary>查询物流</summary>
           <p>仅查这一次。确认后将运单号和快递公司发送给${COURIER_APIS[provider]}，可能消耗查询额度。</p>
           <div class="gt-buttons"><select aria-label="快递公司"><option value="">选择快递公司</option>${Object.entries(state.courier.carriers||{}).map(([id,name])=>
             `<option value="${escapeHTML(id)}">${escapeHTML(name)}</option>`).join("")}</select>
           <button type="button" data-op="lookup" class="gt-main">确认查询</button></div>
           <section class="timeline" aria-live="polite"></section></details>` : "";
      return `<div class="gt-personal" data-item="${escapeHTML(x.key)}"><div class="gt-line"><span><b>${escapeHTML(title)}</b><small>${info||"未填写驿站"}</small></span>
        ${x.done?"已取":ticket}</div>
        <div class="gt-buttons">${actions}<button data-op="${x.done?'undo':'done'}">${x.done?"恢复":"标为已取"}</button>${x.done?"":'<button data-op="edit">编辑</button>'}<button data-op="delete">删除</button></div>${query}</div>`;
    }).join("");
    const hint=this._hass?.user?.is_admin && !canQuery && state.items.some(x=>x.tracking&&!x.done)
      ? "<p>需要查询物流时，请在裹迹账号配置中开启第三方物流查询，并在卡片启用物流弹窗。</p>" : "";
    return `<p>运单号和取件码至少填一项。仅你可见，保存 90 天，不自动查询，不计入平台统计或自动化。</p>
      <details class="gt-entry" ${editing||!cards?"open":""}><summary>${editing?"编辑补录":"＋ 添加运单或取件码"}</summary>
      <div class="gt-fields">${[["tracking","运单号（支持纯数字）",48],["label","包裹名称",48],["ticket","取件码",24],["station","驿站",60]].map(([k,t,l])=>`<label>${t}<input autocomplete="off" name="${k}" maxlength="${l}" value="${escapeHTML(e[k]||"")}"></label>`).join("")}</div>
      <div class="gt-buttons"><button data-op="save" class="gt-main">确认保存</button>${editing?'<button data-op="cancel">取消编辑</button>':""}</div>
      <details><summary>从取件短信识别</summary><label>粘贴一条取件短信<textarea maxlength="1500" rows="2" class="gt-sms" placeholder="只在本机识别，不会上传原文"></textarea></label>
      <button type="button" data-op="parse">识别并预填</button></details></details>${hint}
      ${this._config.show_tracking && state.items.some(x=>x.tracking)
        ? `<div class="gt-line"><button type="button" data-op="toggle-numbers" aria-pressed="${full}">${full?"遮挡单号":"显示完整单号"}</button><small>仅本次查看</small></div>` : ""}${cards}`;
  }

  _aliasPanel(state) {
    return `<p>给包含指定关键词的驿站加上个人别名。最近设置的规则优先，仍会保留原站名。</p>
    <div class="gt-fields"><label>驿站名包含<input maxlength="36" name="keyword" placeholder="如 小区东门"></label>
    <label>我的别名<input maxlength="30" name="label" placeholder="如 回家路上"></label></div>
    <button data-op="alias" class="gt-main">保存规则</button>
    ${state.aliases.map((a,i)=>`<div class="gt-line"><span>${escapeHTML(a.keyword)} → ${escapeHTML(a.label)}</span><button data-op="unalias" data-index="${i}">移除</button></div>`).join("")}`;
  }

  _parsePickupMessage(text) {
    return parsePickupMessage(text);
  }

  async _openTools(personalFirst = false) {
    if (this._dialog || !this._payload.organizer || !this._hass?.user?.id) return;
    const user=this._hass.user.id;
    const personal=this._config.show_pickup && this._config.show_pickup_list;
    const tabs=[["stats","取件统计"],...(personal?[["items","我的补录"],["alias","驿站别名"]]:[]),...(this._hass.user.is_admin?[["log","同步记录"]]:[])];
    const dlg=this._showDialog("取件工具",`<div class="gt-desk"><nav>${tabs.map(([id,label])=>`<button type="button" data-tab="${id}">${label}</button>`).join("")}</nav><div class="gt-pane"></div><div class="gt-message" role="status"></div></div>`);
    const pane=dlg.querySelector(".gt-pane"), message=dlg.querySelector(".gt-message");
    let tab=personalFirst && personal ? "items" : "stats", state=null, edit=null, busy=false, dirty=false;
    let fullNumbers=this._config.show_tracking_number;
    const alive=()=>this._dialog===dlg && dlg.open && this._hass?.user?.id===user;
    const paint=()=>{
      if(!alive()) return;
      dlg.querySelectorAll("[data-tab]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.tab===tab)));
      pane.innerHTML=tab==="stats"?this._toolsStats():tab==="log"?this._syncPanel():
        !state?"正在读取个人设置…":tab==="items"?this._personalPanel(state,edit,fullNumbers):this._aliasPanel(state);
      this._bindPickupCopy(pane);
    };
    const change=async(data)=>{
      if(busy || !alive())return;
      busy=true;message.textContent="";
      try {
        const reply=await this._hass.callWS({type:"guotrace/organizer",revision:state?.revision||"",...data});
        if(!alive())return;
        state=reply;
        this._payload.station_aliases=reply.aliases || [];
        if(data.action!=="get") {edit=null;dirty=false;this._pendingRender=true;message.textContent="已保存";}
        if(tab==="items"||tab==="alias")paint();
      }catch(e) {
        if(alive())message.textContent=e?.code==="conflict"?"内容已在其他设备上修改，请重新打开。":
          e?.code==="invalid_item"?"请检查运单号、取件码格式或是否重复添加。":"操作失败，请检查连接或更新集成。";
      }finally{busy=false;}
    };
    const discard=()=>!dirty || window.confirm("放弃还没保存的编辑？");
    dlg.addEventListener("cancel",event=>{if(busy||!discard())event.preventDefault();});
    pane.addEventListener("input",event=>{if(!event.target.closest(".gt-lookup"))dirty=true;});
    dlg.querySelector(".gt-desk").addEventListener("click",async(event)=>{
      const button=event.target.closest("button");
      if (!button || busy || !alive())return;
      if (tab==="log" && button.dataset.report) {
        await this._feedbackAction(button);
        return;
      }
      const next=button.dataset.tab;
      if(next) {
        if(tab===next || !discard())return;
        fullNumbers=this._config.show_tracking_number;
        tab=next;dirty=false;edit=null;message.textContent="";paint();
        if(!state && (tab==="items" || tab==="alias"))await change({action:"get"});
        return;
      }
      const action=button.dataset.op;
      if(!action||!state)return;
      const field=name=>pane.querySelector('[name="'+name+'"]');
      const key=button.closest("[data-item]")?.dataset.item;
      message.textContent="";
      if(action==="toggle-numbers"){
        if(tab!=="items" || !this._config.show_tracking)return;
        fullNumbers=!fullNumbers;
        // Leave draft fields and the embedded carrier selector intact.
        const numbers=new Map(state.items.map(x=>[x.key,x.tracking]));
        pane.querySelectorAll(".gt-waybill").forEach(label=>{
          const number=numbers.get(label.closest("[data-item]").dataset.item);
          label.textContent=fullNumbers?number:maskTracking(number);
        });
        button.textContent=fullNumbers?"遮挡单号":"显示完整单号";
        button.setAttribute("aria-pressed",String(fullNumbers));
        return;
      }
      if(action==="copy-number" || action==="open-tracker"){
        const number=state.items.find(x=>x.key===key)?.tracking;
        if(tab!=="items" || !this._config.show_tracking || !number)return;
        if(action==="open-tracker")this._openPersonalTracker(number);
        else {
          const ok=await this._copyPersonalNumber(number,button);
          if(alive() && button.isConnected)message.textContent=ok?"已复制完整运单号":"自动复制受限，请显示完整单号后长按复制。";
        }
        return;
      }
      if(action==="lookup"){
        const block=button.closest(".gt-lookup"), select=block.querySelector("select"), box=block.querySelector(".timeline");
        if(!select.value){message.textContent="请先选择快递公司";return;}
        busy=true;button.disabled=select.disabled=true;box.textContent="正在查询…";
        try{
          const res=await this._hass.callWS({type:"guotrace/organizer",action,key,revision:state.revision,
            provider:state.courier.provider,carrier:select.value});
          if(!alive())return;
          if(res.state==="not_eligible")box.textContent="该单号已有平台记录、已隐藏或发生变化，请核对后再查。";
          else if(res.state==="busy")box.textContent="请在 "+Number(res.retry_after)+" 秒后再查询。";
          else if(res.state==="unavailable")box.textContent="查询服务已变更，请重新打开我的补录。";
          else box.innerHTML=this._timelineHTML(res.timeline||[],res.state,0,res.timeline_source,res.carrier);
        }catch{
          if(alive())box.textContent="查询未完成，请重新打开我的补录并检查服务配置。";
        }finally{busy=false;button.disabled=select.disabled=false;}
        return;
      }
      if(action==="parse"){
        const values=this._parsePickupMessage(pane.querySelector(".gt-sms").value);
        if(!values){message.textContent="没有识别到唯一取件码，请粘贴一条取件短信或手动填写。";return;}
        for(const [k,v] of Object.entries(values))field(k).value=v;
        pane.querySelector(".gt-sms").value="";
        message.textContent="请核对预填结果，再确认保存。";dirty=true;return;
      }
      if(action==="save"){
        const request={action,key:edit?.key||""};
        for(const k of ["label","ticket","station","tracking"])request[k]=field(k).value.trim();
        if(!request.ticket&&!request.tracking){message.textContent="请填写运单号或取件码";return;}
        await change(request);return;
      }
      if(action==="alias"){await change({action,keyword:field("keyword").value,label:field("label").value});return;}
      if(!discard())return;
      if(action==="edit"||action==="cancel"){dirty=false;edit=action==="edit"?state.items.find(x=>x.key===key):null;paint();pane.querySelector("[name=ticket]")?.focus();return;}
      if(action==="delete"&&!window.confirm("删除这条个人补录？"))return;
      await change({action,key:action==="unalias"?state.aliases[Number(button.dataset.index)].keyword:key});
    });
    paint();
    if(tab==="items")await change({action:"get"});
  }

  async _changeCollection(parcel,dialog,button) {
    if (!this._hass?.user?.is_admin || this._dialog!==dialog) return;
    const undo=Boolean(parcel.manual_collection_at);
    if(!window.confirm((undo?"恢复为平台状态？":"确认已经取走这件包裹？")+" 这会更新全家的裹迹卡片和数量传感器，可能触发自动化。不会更改电商订单。"))return;
    button.disabled=true;
    try {
      await this._hass.callWS({type:"guotrace/collection",entry_id:parcel.entry_id,parcel_id:parcel.parcel_id,
        undo,expected:parcel.manual_collection_at||""});
      if (this._dialog===dialog)dialog.close();
      this._reloadSnapshot();
    }catch {
      if(this._dialog===dialog){button.disabled=false;dialog.querySelector(".collect-error").textContent="保存失败或状态已变化，请刷新后重试。";}
    }
  }

  _managementBar(visible) {
    if (!this._loaded || this._config.display_mode === "summary") return "";
    const count = this._pickupItems(visible).length;
    const map = this._canMap ? `<button type="button" class="gt-map-switch" aria-pressed="${this._mapMode}">${this._mapMode ? "返回列表" : "包裹地图"}</button>` : "";
    const tools = this._payload.organizer && this._config.show_tools && !this._overview
      ? '<button class="gt-tools-open" type="button" aria-haspopup="dialog">取件工具</button>' : "";
    const personal = tools && this._config.show_pickup && this._config.show_pickup_list
      ? '<button class="gt-personal-open" type="button" aria-haspopup="dialog">我的运单</button>' : "";
    const list = map + tools + personal + (!this._overview && this._config.show_tools && this._accounts().some(a=>a.login) ? this._loginButton() : "") + (count ? `<button type="button" class="pickup-list-open" aria-haspopup="dialog">取件清单 · ${count} 件</button>` : "");
    if (!this._hass?.user?.is_admin || this._overview)
      return list ? `<div class="manage-bar">${list}</div>` : "";
    const hidden = this._payload.hidden_items?.length || 0;
    const manageable = this._accountFilteredPackages().filter(p => p.visibility_id);
    const issues = manageable.filter(p => canonicalStatus(p) === "exception").length;
    const canSelect = manageable.some(p => this._activeStatus === "all" || canonicalStatus(p) === this._activeStatus);
    const follows = this._followOnly || this._accounts().some(a => typeof a.follow_all === "boolean");
    if (!canSelect && !issues && !hidden && !follows && !list) return "";
    return `<div class="manage-bar">
      ${list}
      ${follows ? `<button type="button" class="filter-followed" aria-pressed="${this._followOnly}">★ 只看已关注</button>
        <button type="button" class="follow-settings">关注设置</button>` : ""}
      ${canSelect ? '<button type="button" data-manage="hide">管理包裹</button>' : ""}
      ${issues ? `<button type="button" data-manage="hide_exceptions">清理异常 · ${issues}</button>` : ""}
      ${hidden ? `<button type="button" data-manage="restore">已隐藏 · ${hidden}</button>` : ""}
    </div>`;
  }

  _pickupItems(visible) {
    if (!this._config.show_pickup_list || !this._config.show_pickup || this._config.display_mode === "summary")
      return [];
    return (visible || this._visiblePackages()).filter(p => canonicalStatus(p) === "ready_for_pickup");
  }

  _pickupSheet(items) {
    const stations = new Map();
    const accounts = this._menuAccounts();
    items.forEach((p, index) => {
      const station = this._stationName(p);
      const code = normalizedText(p.pickup_code);
      const id = normalizedText(p.entry_id || p.account_id);
      const shared = linkedIds(p).size > 1;
      const entry = accounts.find(a => accountId(a) === id);
      const alias = normalizedText(entry?.name || entry?.account_name || p.account_name);
      const label = this._config.show_platform
        ? this._accountLabel(entry || {entry_id:id,account_name:alias,platform:p.source}, accounts)
        : alias;
      const account = this._config.show_account ? (shared ? "多个账号可见" : label) : "";
      if (!stations.has(station)) stations.set(station, {rows:new Map(),count:0});
      const group = stations.get(station);
      group.count++;
      const canCombine = code && station && id && !shared && (!p.account_scope || p.account_scope === "direct");
      const key = canCombine ? JSON.stringify([id,code]) : index;
      if (!group.rows.has(key)) group.rows.set(key,{account,code,count:0,hint:pickupHint(p,true),origin:p.pickup_source});
      if (group.rows.get(key).origin !== p.pickup_source) group.rows.get(key).origin = "";
      group.rows.get(key).count++;
    });
    return [...stations].map(([station,group]) => `<section class="pickup-station">
      <h4>${escapeHTML(station || "未提供驿站")}<small>${group.count} 件</small></h4>
      ${[...group.rows.values()].map(row => `<div class="pickup-ticket">
        <span>${row.account ? escapeHTML(row.account) + " · " : ""}${row.count} 件${row.code && this._config.show_platform && Object.hasOwn(TICKET_ORIGIN,row.origin) ? " · " + TICKET_ORIGIN[row.origin] : ""}</span>
        ${row.code ? `<button type="button" class="copy-pickup" title="复制取件码" aria-label="取件码 ${escapeHTML(row.code)}"><strong>${escapeHTML(row.code)}</strong></button>` : `<small>${row.hint}</small>`}
      </div>`).join("")}
    </section>`).join("");
  }

  _openPickupSheet() {
    const items = this._pickupItems();
    if (this._dialog || !items.length) return;
    this._showDialog(`取件清单 · ${items.length} 件`, this._pickupSheet(items) +
      '<p class="pickup-tip">点击取件码复制 · 仅列出当前筛选范围内的待取件</p>');
  }

  _bindPickupCopy(root) {
    root.querySelectorAll(".copy-pickup").forEach(button => {
      button.onclick = async event => {
        event.stopPropagation();
        const strong = button.querySelector("strong");
        if (!strong || button.disabled) return;
        const code = strong.textContent;
        button.disabled = true;
        let copied = false;
        try {
          if (navigator.clipboard?.writeText) {
            await navigator.clipboard.writeText(code);
            copied = true;
          }
        } catch { /* Some WebViews only allow selection-based copying. */ }
        if (!copied && button.isConnected) {
          const range = document.createRange();
          range.selectNodeContents(strong);
          const selection = window.getSelection();
          selection?.removeAllRanges();
          selection?.addRange(range);
          try { copied = !!selection && selection.toString() === code && document.execCommand("copy"); }
          catch { /* Keep the selected code available for manual copying. */ }
          if (copied) selection.removeAllRanges();
        }
        if (copied) {
          strong.textContent = "已复制";
          setTimeout(() => { strong.textContent = code; button.disabled = false; }, 1200);
        } else {
          button.disabled = false;
          button.title = "请长按或手动复制";
          const tip = root.querySelector(".pickup-tip");
          if (tip) tip.textContent = "当前浏览器限制复制，请长按取件码或手动复制。";
        }
      };
    });
  }

  _followLinks(parcel) {
    if (!this._hass?.user?.is_admin || this._config.display_mode === "summary") return [];
    return (parcel?.linked_accounts || []).filter(a => a.entry_id && a.parcel_id && typeof a.followed === "boolean");
  }

  _followStar(parcel) {
    if (!this._config.show_details && !this._config.show_timeline) return "";
    const links = this._followLinks(parcel);
    if (!links.length) return "";
    const on = links.some(a => a.followed);
    const label = links.length > 1 ? "按账号设置关注" : on ? "取消关注" : "关注快递";
    return `<button type="button" class="follow-star" aria-pressed="${on}" title="${label}" aria-label="${label}">${on ? "★" : "☆"}</button>`;
  }

  async _changeFollow(target, action, button, feedback) {
    const account = !target.parcel_id;
    const user = this._hass?.user;
    if (!user?.is_admin || button.disabled) return;
    button.disabled = true;
    const message = {type:"guotrace/follow", entry_id:target.entry_id,
      scope:account ? "account" : "parcel", action};
    if (!account) message.parcel_id = target.parcel_id;
    try {
      const result = await this._hass.callWS(message);
      if (user.id !== this._hass?.user?.id || !this._hass?.user?.is_admin) return;
      if (typeof result?.[account ? "follow_all" : "followed"] !== "boolean") throw new Error();
      Object.assign(target, result);
      if (account) {
        for (const p of this._payload.packages) {
          for (const link of this._followLinks(p)) {
            if (link.entry_id === target.entry_id && !link.override) link.followed = target.follow_all;
          }
        }
      }
      feedback(account ? "已更新账号默认设置" : result.followed ? "已关注" : "已取消关注");
      this._render(true);
    } catch {
      feedback("关注设置未确认，请刷新后重试", true);
    } finally {
      button.disabled = false;
    }
  }

  _followPanel(links, account = false) {
    if (!links.length) return "";
    const items = links.map((a,i) => {
      const on = account ? a.follow_all : a.followed;
      const list = this._menuAccounts();
      const label = this._accountLabel(list.find(item => accountId(item) === a.entry_id) || a, list, true);
      return `<div class="follow-row" data-follow-index="${i}">
        <span>${escapeHTML(label)}${!account && a.override ? " · 单独设置" : ""}</span>
        ${!account && a.override ? '<button type="button" data-follow="reset">恢复默认</button>' : ""}
        <button type="button" aria-pressed="${on}" data-follow="${on ? "unfollow" : "follow"}">${account
          ? (on ? "全部关注 · 开" : "全部关注 · 关") : (on ? "★ 取消关注" : "☆ 关注")}</button></div>`;
    }).join("");
    return `<section class="follow-panel"><strong>${account ? "自动关注全部快递" : "物流关注"}</strong>
      ${items}<small>${account ? "适用于当前及后续包裹，单独设置优先。管理员共享关注设置。" : "在「裹迹 · 包裹动态提醒」蓝图里选择「只提醒已关注」，保存并启用自动化。"}</small>
      <div role="status"></div></section>`;
  }

  _bindFollowPanel(dialog, links, account = false) {
    const panel = dialog.querySelector(".follow-panel");
    if (!panel) return;
    panel.onclick = event => {
      const button = event.target.closest("button[data-follow]");
      if (!button) return;
      const row = button.closest(".follow-row");
      const target = links[Number(row.dataset.followIndex)];
      if (!target || row.getAttribute("aria-busy") === "true") return;
      row.setAttribute("aria-busy","true");
      this._changeFollow(target, button.dataset.follow, button, (message, failed) => {
        if (this._dialog !== dialog) return;
        if (!failed) {
          const next = document.createElement("template");
          next.innerHTML = this._followPanel(links, account);
          row.replaceWith(next.content.querySelectorAll(".follow-row")[Number(row.dataset.followIndex)]);
        }
        row.removeAttribute("aria-busy");
        panel.querySelector("[role=status]").textContent = message;
      });
    };
  }

  _openFollowSettings() {
    const accounts = this._accounts().filter(a => typeof a.follow_all === "boolean");
    const dialog = this._showDialog("关注设置", this._followPanel(accounts, true) +
      '<p class="follow-tip">要接收通知，请为相应账号启用「包裹动态提醒」自动化，跟踪范围选「只提醒已关注」。</p>');
    this._bindFollowPanel(dialog, accounts, true);
  }

  _manage(action, single = null) {
    if (!this._hass?.user?.is_admin || this._config.display_mode === "summary") return;
    const restore = action === "restore";
    const issues = action === "hide_exceptions";
    const rows = single ? [single] : restore ? this._payload.hidden_items || [] :
      this._accountFilteredPackages().filter(p => p.visibility_id && (issues
        ? canonicalStatus(p) === "exception"
        : this._activeStatus === "all" || canonicalStatus(p) === this._activeStatus));
    if (!rows.length) return;
    const pending = single?.kind === "pending_shipment";
    const title = restore ? "恢复已隐藏包裹" : issues ? "清理异常包裹" : pending ? "隐藏待发货订单" : single?.kind === "order" ? "隐藏订单" : "隐藏包裹";
    this._closeDetails();
    const dialog = this._showDialog(title, `
      <div class="manage-body">
        <p>${restore ? "恢复后，所选订单或运单将在裹迹卡片中重新显示。" :
          pending || single?.kind === "order" ? "在所有裹迹卡片中隐藏此订单，发货后能关联到的运单也会隐藏。可在「已隐藏」恢复。" :
          "从所有裹迹卡片隐藏所选运单，包括其他账号中的同一运单。可在「已隐藏」恢复。平台订单与传感器保持不变。"}</p>
        ${rows.length > 500 ? "<p>每次最多处理 500 件，确认后可继续处理剩余包裹。</p>" : ""}
        ${rows.length > 1 ? '<label class="select-all"><input type="checkbox"> 全选本页</label>' : ""}
        <div class="manage-list">${rows.slice(0,500).map((p,i) => {
          const source = this._config.show_platform ? PLATFORM_NAMES[p.source] || "" : "";
          const suffix = this._config.show_tracking ? p.masked_tracking_number || maskTracking(p.tracking_number) : "";
          const label = restore ? [source,suffix].filter(Boolean).join(" · ") || `包裹 ${i+1}` :
            this._parcelTitle(p);
          return `<label><input type="checkbox" value="${i}" ${single ? "checked" : ""}>
            <span>${escapeHTML(label)}${!restore ? `<small>${escapeHTML([source, suffix].filter(Boolean).join(" · "))}</small>` : ""}</span></label>`;
        }).join("")}</div>
        <p class="manage-error" role="alert"></p>
        <footer><button type="button" class="cancel">取消</button>
        <button type="button" class="apply"></button></footer>
      </div>`);
    const boxes = [...dialog.querySelectorAll(".manage-list input")];
    const selectAll = dialog.querySelector(".select-all input");
    const apply = dialog.querySelector(".apply");
    const selected = () => boxes.filter(b => b.checked).map(b => rows[Number(b.value)].visibility_id);
    const update = () => {
      const count = selected().length;
      if (selectAll) {
        selectAll.checked = count === boxes.length;
        selectAll.indeterminate = count > 0 && count < boxes.length;
      }
      apply.disabled = !count;
      apply.textContent = `确认${restore ? "恢复" : "隐藏"} ${count} 件`;
    };
    selectAll?.addEventListener("change", () => {
      boxes.forEach(b => { b.checked = selectAll.checked; });
      update();
    });
    boxes.forEach(b => b.addEventListener("change", update));
    update();
    dialog.querySelector(".cancel").onclick = () => dialog.close();
    apply.onclick = async () => {
      const keys = selected();
      if (!keys.length || apply.disabled) return;
      apply.disabled = true;
      boxes.forEach(b => { b.disabled = true; });
      if (selectAll) selectAll.disabled = true;
      const msg = { type: "guotrace/visibility", action, keys };
      if (this._activeAccount !== "all") msg.entry_ids = [this._activeAccount];
      else if (this._config.entry_ids.length) msg.entry_ids = [...this._config.entry_ids];
      try {
        await this._hass.callWS(msg);
        if (this._dialog === dialog) this._reloadVisibility();
      } catch {
        if (this._dialog !== dialog) return;
        dialog.querySelector(".manage-error").textContent = "保存失败，请检查管理员权限并刷新后重试。";
        boxes.forEach(b => { b.disabled = false; });
        if (selectAll) selectAll.disabled = false;
        update();
      }
    };
  }

  _timelineHTML(events, state = "ready", retry = 0, source = "", carrier = "", supplement = "") {
    const rows = events.filter(e => e && typeof e === "object");
    if (rows.every(e => timestamp(e.time))) rows.sort((a, b) => timestamp(b.time) - timestamp(a.time));
    const messages = {
      loading: "正在查询物流轨迹…",
      missing: "当前账号中找不到这件包裹，请关闭后刷新账号。",
      busy: `查询较频繁，请在 ${Math.max(1, Number(retry) || 1)} 秒后重试。`,
      token_refresh: "临时令牌更新未完成，请等待下次同步后再查看物流。",
      authentication: "登录已失效，请在设备与服务中重新认证此账号。",
      verification: "平台需要验证，请先在官方应用或网站完成验证，避免连续刷新或重复登录。",
      unsupported: "此平台仅提供已同步的信息，暂无更多轨迹。",
      empty: "平台本次未返回更多物流轨迹。",
      no_trace: "平台未返回可读取的轨迹。",
      api_offer: "已添加的账号均未提供这张运单的轨迹。",
      api_failed: "第三方查询未成功，请核对服务权限、额度和快递公司。部分承运商还需验证手机号。",
      api_empty: "第三方本次未返回轨迹，稍后可再试。",
      unavailable: "暂时无法查询物流，请稍后重试。",
    };
    const hints = {
      off: "这个拼多多账号未开启补查。可在「设置 → 设备与服务 → 裹迹」中单独配置该账号的菜鸟或淘宝补查。",
      unavailable: "该账号配置的补查来源不可用，请检查所选菜鸟或淘宝账号的同步状态。",
      paused: "菜鸟补查已暂停，请稍后重试，或检查所选账号是否需要验证。",
      ready: "已配置菜鸟补查，当前仍无轨迹。请在拼多多订单详情中核对物流。",
    };
    const note = !rows.length && ["no_trace", "empty"].includes(state) && Object.hasOwn(hints, supplement)
      ? messages[state] + hints[supplement] : Object.hasOwn(messages, state) ? messages[state] : "";
    const provider = source === "pdd" ? "拼多多" : source === "cainiao" ? "菜鸟补查" : source === "matched" ? "同运单轨迹" :
      Object.hasOwn(COURIER_APIS, source) ? COURIER_APIS[source] : "";
    const attribution = provider ? `<span>${provider}${carrier ? " · " + escapeHTML(carrier) : ""}</span>` : "";
    const retryable = ["busy", "unavailable"].includes(state);
    return `<h3>物流轨迹${rows.length ? `<span>${rows.length} 条</span>` : ""}${attribution}</h3>
      ${note ? `<p class="trace-note" role="status">${escapeHTML(note)}
        ${retryable ? '<button type="button" class="trace-retry">重试</button>' : ""}</p>` : ""}
      ${rows.length ? `<ol>${rows.map((event, index) => {
        const text = eventText(event.text || event.description || event.status) || "物流更新";
        const location = this._config.show_location && normalizedText(event.location);
        return `<li class="${index === 0 ? "latest" : ""}">
          <time>${escapeHTML(formatDateTime(event.time) || "时间未知")}</time>
          <p>${escapeHTML(text)}</p>${location ? `<small>${escapeHTML(location)}</small>` : ""}
        </li>`;
      }).join("")}</ol>` : ""}`;
  }

  async _loadTimeline(dialog, parcel, lookup = {}) {
    const section = dialog.querySelector(".timeline");
    if (!section || this._dialog !== dialog) return;
    const events = Array.isArray(parcel.timeline) ? parcel.timeline : [];
    const recheckPickup = ["cainiao", "taobao", "pdd"].includes(parcel.source) && canonicalStatus(parcel) === "ready_for_pickup";
    if (events.length > 1 && !recheckPickup) {
      section.innerHTML = this._timelineHTML(events, "ready", 0, parcel.timeline_source);
      return;
    }
    const entry = parcel.entry_id;
    if (!entry || !parcel.parcel_id || !this._hass?.callWS ||
        (this._activeAccount !== "all" && this._activeAccount !== entry) ||
        (this._config.entry_ids.length && !this._config.entry_ids.includes(entry))) {
      section.innerHTML = this._timelineHTML(events, "missing");
      return;
    }
    section.innerHTML = this._timelineHTML(events, "loading");
    let result;
    try {
      result = await this._hass.callWS({
        type: "guotrace/timeline", entry_id: entry, parcel_id: parcel.parcel_id, ...lookup,
      });
    } catch {
      result = {state: "unavailable"};
    }
    if (this._dialog !== dialog || !dialog.open) return;
    const recipientSigned = result?.completion_status === "delivered";
    if ((result?.pickup_available || result?.station_arrival) && result.timeline_source !== "matched") {
      this._pendingRender = true;
      this._reloadSnapshot();
      const hint = dialog.querySelector(".pickup small");
      if (hint && result.pickup_available) hint.textContent = "已获取取件码，返回列表查看";
      const label = dialog.querySelector(".status-label");
      if (label && result.station_arrival) label.textContent = "待取件";
    }
    if ((result?.pickup_confirmed || recipientSigned) && result.timeline_source !== "matched") {
      dialog.querySelector(".pickup")?.remove();
      const status = dialog.querySelector(".status-label");
      if (status) status.textContent = recipientSigned ? "已签收" : "已取件";
      if (recipientSigned && timestamp(result.completion_time)) {
        const latest = result.timeline?.find(row => row.time === result.completion_time);
        const line = dialog.querySelector(".latest-event");
        if (line && latest?.text) line.textContent = eventText(latest.text);
        const label = dialog.querySelector(".latest-time");
        if (label) {
          label.dateTime = new Date(timestamp(result.completion_time)).toISOString();
          label.textContent = formatDateTime(result.completion_time);
          label.title = "签收时间 " + label.textContent;
        }
      }
      this._pendingRender = true;
      // Read the updated HA snapshot even if the account's sensors are disabled.
      // This does not trigger a provider refresh.
      this._reloadSnapshot();
    }
    const fetched = Array.isArray(result?.timeline) ? result.timeline : [];
    const state = result?.state || "unavailable";
    const unique = new Set();
    // A verified order page supersedes the previous relay, including its attribution.
    const directPdd = parcel.source === "pdd" && result?.timeline_source === "pdd" && fetched.length > 0;
    const combined = (directPdd ? fetched : [...fetched, ...events]).filter(event => {
      if (!event) return false;
      const key = JSON.stringify([event.time, event.text, event.location]);
      if (unique.has(key)) return false;
      unique.add(key);
      return true;
    });
    if (fetched.length && (directPdd || combined.length > events.length) && !recipientSigned &&
        !result.pickup_confirmed && result.timeline_source !== "matched" &&
        this._payload.packages?.includes(parcel)) {
      // Keep newly fetched scans on this account's card until the next snapshot.
      parcel.timeline = combined;
      parcel.timeline_source = result.timeline_source || parcel.timeline_source;
      if (this._mapMode) this._pendingRender = true;
    }
    section.innerHTML = this._timelineHTML(combined, state, result?.retry_after,
      result?.timeline_source || parcel.timeline_source, result?.carrier, result?.pdd_supplement);
    section.querySelector(".trace-retry")?.addEventListener("click", () => this._loadTimeline(dialog, parcel));
    if (state === "api_offer" && !combined.length && this._hass?.user?.is_admin &&
        Object.hasOwn(COURIER_APIS, result.provider)) {
      const label = COURIER_APIS[result.provider];
      const choices = Object.entries(result.carriers || {});
      const name = choices.find(([id]) => id === result.carrier_id)?.[1];
      const picker = name ? `<strong>${escapeHTML(name)}</strong>` : `<select aria-label="快递公司">
        <option value="">选择快递公司</option>${choices.map(([id, text]) =>
          `<option value="${escapeHTML(id)}">${escapeHTML(text)}</option>`).join("")}</select>`;
      section.insertAdjacentHTML("beforeend", `<div class="courier-check">
        <small>将运单号和快递公司发给${label}，可能消耗查询额度。</small>
        ${picker}<button type="button" ${name ? "" : "disabled"}>用${label}查询</button></div>`);
      const select = section.querySelector(".courier-check select");
      const button = section.querySelector(".courier-check button");
      select?.addEventListener("change", () => { button.disabled = !select.value; });
      button.onclick = () => {
        const carrier_id = select ? select.value : result.carrier_id;
        if (!carrier_id || button.disabled) return;
        button.disabled = true;
        this._loadTimeline(dialog, parcel, {provider:result.provider, carrier_id});
      };
    }
  }

  _noteEditor(parcel) {
    if (!this._notesEnabled || !parcel.entry_id || !parcel.parcel_id ||
        typeof parcel.note_revision !== "string") return "";
    const modes = ["below", "replace"].includes(parcel.note_mode)
      ? `<fieldset class="note-mode">
          <legend>显示方式</legend>
          <label><input type="radio" name="note-mode" value="below"><span>名称下方显示</span></label>
          <label><input type="radio" name="note-mode" value="replace"><span>替换包裹名称</span></label>
        </fieldset>` : "";
    return `<section class="note-box" aria-label="我的备注">
      <div class="note-read">
        <div><strong>我的备注</strong><small>仅当前 HA 用户可见</small></div>
        <button type="button" class="note-edit"></button>
        <p></p>
      </div>
      <div class="note-fields" role="group" aria-label="编辑备注" hidden>
        <label>我的备注<input type="text" maxlength="120" enterkeyhint="done" placeholder="例如，生日礼物，先别拆" autocomplete="off" spellcheck="false"></label>
        ${modes}
        <div class="note-actions">
          <button type="button" class="note-clear">清空</button>
          <button type="button" class="note-cancel">取消</button>
          <button type="button" class="note-save">保存</button>
        </div>
      </div>
      <small class="note-status" role="status"></small>
    </section>`;
  }

  _bindNoteEditor(dialog, parcel) {
    const box = dialog.querySelector(".note-box");
    if (!box) return;
    const read = box.querySelector(".note-read");
    const edit = box.querySelector(".note-edit");
    const fields = box.querySelector(".note-fields");
    const input = fields.querySelector('input[type="text"]');
    const modes = fields.querySelector(".note-mode");
    const below = modes?.querySelector('[value="below"]');
    const replace = modes?.querySelector('[value="replace"]');
    const selectedMode = () => replace?.checked ? "replace" : "below";
    const heading = dialog.querySelector(".parcel-content h4");
    const saveButton = fields.querySelector(".note-save");
    const clear = fields.querySelector(".note-clear");
    const cancel = fields.querySelector(".note-cancel");
    const hide = dialog.querySelector(".hide-one");
    const status = box.querySelector(".note-status");
    const user = this._hass.user.id;
    let note = parcel.note || "";
    let mode = parcel.note_mode || "below";
    let revision = parcel.note_revision;
    let saving = false;
    const show = (editing, hint = "") => {
      read.hidden = editing;
      fields.hidden = !editing;
      if (hide) hide.disabled = editing;
      const asTitle = mode === "replace" && !!note;
      read.querySelector("p").textContent = asTitle && heading ? "" : note;
      read.querySelector("strong").textContent = asTitle ? "已用备注替换名称" : "我的备注";
      if (heading) heading.textContent = this._parcelTitle({...parcel, note, note_mode:mode});
      if (modes) {
        below.checked = !asTitle;
        replace.checked = asTitle;
      }
      edit.textContent = note ? "修改备注" : "添加备注";
      input.value = note;
      status.textContent = hint;
      if (editing) input.focus();
    };
    show(false);
    // A touch outside after the software keyboard moves must not discard a draft.
    dialog.addEventListener("cancel", event => {
      if (fields.hidden || (!saving && input.value === note && selectedMode() === mode)) return;
      event.preventDefault();
      if (!saving) status.textContent = "备注尚未保存，请点保存或取消编辑。";
    });
    box.addEventListener("click", event => event.stopPropagation());
    edit.onclick = () => show(true);
    clear.onclick = () => {
      input.value = "";
      if (below) below.checked = true;
      status.textContent = "保存后清空备注，恢复原名称";
      input.focus();
    };
    input.oninput = () => { status.textContent = ""; };
    cancel.onclick = () => {
      show(false);
      edit.focus();
    };
    // Save directly. An outer dashboard may prevent the click's default submit.
    const save = async event => {
      event.preventDefault();
      if (saving || fields.hidden || this._dialog !== dialog) return;
      if (!this._notesEnabled || user !== this._hass?.user?.id) {
        status.textContent = "当前用户或卡片设置已变化，请重新打开包裹。";
        return;
      }
      const text = input.value.trim();
      const requestedMode = text ? selectedMode() : "below";
      saving = true;
      if (modes) modes.disabled = true;
      for (const field of [input, clear, cancel, saveButton]) field.disabled = true;
      saveButton.textContent = "保存中…";
      status.textContent = "正在保存…";
      let timer;
      try {
        const result = await Promise.race([
          this._hass.callWS({
            type: "guotrace/set_note", entry_id: parcel.entry_id, parcel_id: parcel.parcel_id,
            note: text, note_revision: revision,
            ...(modes ? {note_mode: requestedMode} : {}),
          }),
          new Promise((_, reject) => {
            timer = setTimeout(() => reject({code:"timeout"}), 15000);
          }),
        ]);
        if (user !== this._hass?.user?.id || !this._notesEnabled) return;
        if (typeof result?.note !== "string" || typeof result.note_revision !== "string") throw new Error();
        note = result.note;
        mode = result.note_mode === "replace" && note ? "replace" : "below";
        revision = result.note_revision;
        const changes = {note, note_revision: revision, ...(modes ? {note_mode:mode} : {})};
        Object.assign(parcel, changes);
        const current = this._payload.packages.find(p =>
          p.entry_id === parcel.entry_id && p.parcel_id === parcel.parcel_id);
        if (current && current !== parcel) Object.assign(current, changes);
        if (this._dialog === dialog) {
          show(false, note ? "已保存" : "已清空");
          edit.focus();
        }
        this._render(true);
        // Invalidate other cards in this tab without broadcasting private data.
        window.dispatchEvent(new Event("guotrace-notes-changed"));
      } catch (error) {
        if (this._dialog !== dialog) return;
        if (error?.code === "note_conflict" || error?.code === "missing") {
          status.textContent = "包裹或备注已更新。本次未保存，请复制要保留的文字，关闭后重新打开。";
          this._onNotesChanged();
        } else if (error?.code === "timeout") {
          status.textContent = "保存超时，结果尚未确认。请保留文字，检查连接后重新打开核对。";
          this._onNotesChanged();
        } else if (error?.code === "save_failed") {
          status.textContent = "备注未保存，请检查 HA 本地存储空间和写入权限。";
        } else if (error?.code === "invalid_note") {
          status.textContent = "备注未保存，请检查备注内容及运单是否完整。";
        } else if (error?.code === "unknown_command" || error?.code === "invalid_format") {
          status.textContent = "备注未保存，请更新完整裹迹集成，重启 HA 后刷新页面。";
        } else {
          status.textContent = "备注未保存，请检查 HA 连接和本地存储后重试。";
        }
      } finally {
        clearTimeout(timer);
        saving = false;
        if (modes) modes.disabled = false;
        for (const field of [input, clear, cancel, saveButton]) field.disabled = false;
        saveButton.textContent = "保存";
      }
    };
    saveButton.onmousedown = event => event.preventDefault();
    saveButton.onclick = save;
    input.onkeydown = event => {
      if (event.key !== "Enter") return;
      event.stopPropagation();
      if (!event.isComposing && event.keyCode !== 229 && !event.repeat) return save(event);
    };
  }

  _automationId(parcel) {
    if (!this._hass?.user?.is_admin || !/^[a-f0-9]{24}$/.test(parcel.parcel_id) ||
        !parcel.tracking_number || (parcel.account_scope && parcel.account_scope !== "direct")) return "";
    if (this._activeAccount === "all" && linkedIds(parcel).size > 1) {
      return '<details class="watch-id"><summary>自动化 · 跟踪这件快递</summary>请先在顶部选择要跟踪的账号，再打开这个包裹。</details>';
    }
    return `<details class="watch-id"><summary>自动化 · 跟踪这件快递</summary>
      <p>将标识粘贴到「裹迹 · 包裹动态提醒」蓝图，选择同一个账号。请勿公开分享。</p>
      <div><input aria-label="包裹跟踪标识" readonly value="gt_${parcel.parcel_id}">
        <button type="button" class="copy-watch-id">复制标识</button></div>
      <span role="status"></span>
    </details>`;
  }

  _openDetails(parcel) {
    if (!parcel || this._dialog) return;
    if(this._mapMode) this._mapHandle?.locate?.(parcel);
    const showTrace = this._config.show_timeline || this._config.show_event;
    const canHide = this._hass?.user?.is_admin && parcel.visibility_id;
    const canCollect = this._payload.organizer && canHide && parcel.entry_id && parcel.parcel_id &&
      (parcel.manual_collection_at || canonicalStatus(parcel) === "ready_for_pickup");
    const links = this._followLinks(parcel);
    const dialog = this._showDialog("包裹详情", `
      ${this._renderParcel(parcel, true)}
      ${this._config.show_pickup && parcel.pickup_code && Object.hasOwn(TICKET_ORIGIN,parcel.pickup_source) ? '<small class="collect-hint">取件码来自拼多多 · '+ TICKET_ORIGIN[parcel.pickup_source]+'</small>' : ''}
      ${canCollect ? '<button type="button" class="collect-toggle">'+(parcel.manual_collection_at?'撤销手动已取':'标记已取')+'</button><small class="collect-hint collect-error" role="status">只在本机 HA 生效，全家共享，可撤销。</small>' : ''}
      ${this._noteEditor(parcel)}
      ${this._followPanel(links)}
      ${this._automationId(parcel)}
      ${canHide ? '<button class="hide-one" type="button">隐藏此包裹</button>' : ""}
      ${showTrace ? '<section class="timeline" aria-label="物流轨迹"></section>' : ""}`);
    dialog.querySelector(".collect-toggle")?.addEventListener("click", e=>this._changeCollection(parcel,dialog,e.currentTarget));
    this._bindNoteEditor(dialog, parcel);
    this._bindFollowPanel(dialog, links);
    dialog.querySelector(".copy-watch-id")?.addEventListener("click", async () => {
      const input = dialog.querySelector(".watch-id input");
      const status = dialog.querySelector(".watch-id [role=status]");
      try {
        await navigator.clipboard.writeText(input.value);
        status.textContent = "已复制";
      } catch {
        input.focus();
        input.select();
        status.textContent = "已选中，请手动复制";
      }
    });
    dialog.querySelector(".hide-one")?.addEventListener("click", () => this._manage("hide", parcel));
    if (showTrace && !parcel.manual_collection_at) this._loadTimeline(dialog, parcel);
    if (showTrace && parcel.manual_collection_at)
      dialog.querySelector(".timeline").innerHTML=this._timelineHTML(parcel.timeline || [],"ready",0,parcel.timeline_source);
  }

  _showDialog(title, body) {
    const dialog = document.createElement("dialog");
    this._dialog = dialog;
    dialog.className = "parcel-detail";
    dialog.setAttribute("aria-label", title);
    dialog.innerHTML = `<div class="detail-bar"><strong>${escapeHTML(title)}</strong><button aria-label="关闭" type="button" autofocus>×</button></div>${body}`;
    const requestClose = () => {
      if (dialog.dispatchEvent(new Event("cancel", {cancelable:true}))) dialog.close();
    };
    dialog.querySelector("button").onclick = requestClose;
    dialog.addEventListener("click", event => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) requestClose();
    });
    dialog.addEventListener("close", () => {
      if (this._dialog !== dialog) return;
      const pending = this._pendingRender;
      this._closeDetails();
      if (pending) this._render(true);
    }, {once:true});
    dialog.querySelector("img")?.addEventListener("error", e => e.target.replaceWith(PARCEL_PLACEHOLDER), {once:true});
    this.shadowRoot.append(dialog);
    this._bindPickupCopy(dialog);
    dialog.showModal();
    return dialog;
  }

  _bindEvents(parcels = []) {
    const root = this.shadowRoot;
    root.querySelector(".gt-map-switch")?.addEventListener("click", () => {
      this._mapMode = !this._mapMode;
      this._mapSelection = null;
      this._render();
    });
    root.querySelector(".more-parcels")?.addEventListener("click", () => {
      this._page++;
      this._render(true);
    });
    root.querySelectorAll(".more-orders").forEach(button => {
      button.addEventListener("click", () => {
        const key = button.closest("details").dataset.key;
        this._orderPages.set(key, (this._orderPages.get(key) || 1) + 1);
        this._render(true);
      });
    });
    root.querySelectorAll("[data-hide-order]").forEach(button => {
      button.addEventListener("click", () => {
        const order = this._payload.accounts.flatMap(a => a.untracked_orders || [])
          .find(row => row.visibility_id === button.dataset.hideOrder);
        if (order) this._manage("hide", order);
      });
    });
    root.querySelectorAll("[data-manage]").forEach(button => {
      button.addEventListener("click", () => this._manage(button.dataset.manage));
    });
    const search = root.querySelector(".search");
    const applySearch = () => {
      if (!search || search.value === this._query) return;
      const caret = search.selectionStart;
      this._query = search.value;
      this._activeStatus = "all";
      this._render();
      const next = root.querySelector(".search");
      next?.focus({preventScroll:true});
      next?.setSelectionRange(caret, caret);
    };
    search?.addEventListener("input", e => { if (!e.isComposing) applySearch(); });
    search?.addEventListener("compositionend", applySearch);
    root.querySelector(".carrier-filter")?.addEventListener("change", e => {
      this._carrier = e.target.value;
      this._activeStatus = "all";
      this._render();
    });
    root.querySelector(".history-link")?.addEventListener("click", () => {
      this._activeStatus = "delivered";
      this._render();
    });
    root.querySelector(".follow-settings")?.addEventListener("click", () => this._openFollowSettings());
    root.querySelectorAll(".gt-login").forEach(button=>button.addEventListener("click",()=>{
      if (this._dialog) return;
      const html=this._loginPanel(button.dataset.loginId);
      if (html) this._showDialog("登录管理",html);
    }));
    root.querySelector(".gt-tools-open")?.addEventListener("click", () => this._openTools());
    root.querySelector(".gt-personal-open")?.addEventListener("click", () => this._openTools(true));
    root.querySelector(".pickup-list-open")?.addEventListener("click", () => this._openPickupSheet());
    this._bindPickupCopy(root);
    root.querySelector(".filter-followed")?.addEventListener("click", () => {
      this._followOnly = !this._followOnly;
      this._activeStatus = "all";
      this._render();
    });
    root.querySelectorAll(".parcel").forEach((row, i) => {
      row.querySelector(".follow-star")?.addEventListener("click", event => {
        event.stopPropagation();
        const links = this._followLinks(parcels[i]);
        if (links.length !== 1) {
          const dialog = this._showDialog("选择要关注的账号", this._followPanel(links));
          this._bindFollowPanel(dialog, links);
          return;
        }
        const target = links[0];
        this._changeFollow(target, target.followed ? "unfollow" : "follow", event.currentTarget, (text, failed) => {
          this._feedback = text;
          if (failed) this._render(true);
          clearTimeout(this._feedbackTimer);
          this._feedbackTimer = setTimeout(() => { this._feedback = ""; this._updateLabel(); }, 3500);
        });
      });
      if(this._mapMode) row.addEventListener("click",event=>{
        if(event.target.closest("button,a,input,summary,select,textarea,[role=button]")) return;
        if(window.getSelection?.()?.toString()) return;
        row.querySelector(".gt-locate:not(:disabled)")?.click();
      });
      const openers=this._mapMode ? ".timeline-open" : ".parcel-open, .timeline-open";
      row.querySelectorAll(openers).forEach(button => {
        button.addEventListener("click", () => this._openDetails(parcels[i]));
      });
    });
    this.shadowRoot.querySelectorAll(".status-chip").forEach((button) => {
      button.addEventListener("click", () => {
        this._activeStatus = button.dataset.status || "all";
        this._render();
      });
    });
    const select = this.shadowRoot.querySelector(".account-select select");
    select?.addEventListener("change", event => this._activateAccount(event.currentTarget.value || "all"));
    root.querySelectorAll("[data-scope]").forEach(button => {
      button.addEventListener("click", () => {
        const scope = button.dataset.scope;
        if (scope === this._accountScope || !["direct", "linked", "uncertain"].includes(scope)) return;
        this._resetAccount(this._activeAccount);
        this._accountScope = scope;
        return this._load();
      });
    });
    root.querySelectorAll("[data-visibility]").forEach(button => {
      button.addEventListener("click", () => {
        this._visibility = button.dataset.visibility;
        this._activeStatus = "all";
        this._render();
      });
    });
    root.querySelectorAll("[data-refresh]").forEach(button => {
      button.addEventListener("click", () => this._load(true, button.dataset.refresh));
    });
    this.shadowRoot.querySelector(".retry")?.addEventListener("click", () => this._load());
    const brand = this.shadowRoot.querySelector(".brand-logo");
    brand?.addEventListener("error", () => brand.closest(".brand-logo-wrap")?.classList.add("failed"), { once: true });
    this.shadowRoot.querySelectorAll(".parcel-image img").forEach((image) => {
      const failed = () => image.replaceWith(PARCEL_PLACEHOLDER);
      image.addEventListener("error", failed, { once: true });
      if (image.complete && !image.naturalWidth) failed();
    });
  }

  _styles() {
    return `
      :host {
        display: block;
        --gt-accent-soft: color-mix(in srgb, var(--gt-accent) 13%, transparent);
        --gt-border: color-mix(in srgb, var(--primary-text-color) 10%, transparent);
        --gt-muted: var(--secondary-text-color, #6f7782);
        --gt-surface: var(--ha-card-background, var(--card-background-color, #fff));
      }
      * { box-sizing: border-box; }
      button, select { font: inherit; }
      .sr-only { position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; }
      ha-card.guotrace { color-scheme:var(--gt-color-scheme,inherit); display:block; container-type:inline-size; overflow:hidden; border-radius:var(--gt-border-radius); color:var(--primary-text-color); background:var(--gt-custom-card-background, var(--gt-surface)); }
      .totals { padding: 0 var(--gt-card-padding) var(--gt-card-padding); }
      .totals:first-child { padding-top: var(--gt-card-padding); }
      .metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: min(2cqw, 12px); }
      .metric { border-radius: 14px; padding: 12px 4px; text-align: center; overflow-wrap: anywhere;
        background: color-mix(in srgb, var(--signal) 9%, transparent); }
      .metric span { font-size: calc(12px * var(--gt-font-scale)); }
      .metric span::before { content: ""; display: inline-block; width: 6px; height: 6px; border-radius: 50%;
        background: var(--signal); vertical-align: 2px; margin-right: 4px; }
      .metric b { display: block; margin-top: 5px; font-size: calc(25px * var(--gt-font-scale));
        line-height: 1.15; font-variant-numeric: tabular-nums; }
      .additional { margin-top: 10px; color: var(--gt-muted); font-size: calc(12px * var(--gt-font-scale)); }
      .summary .header-actions { width: auto; }
      @container (max-width: 349px) { .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
      .card-shell { width: 100%; max-width: var(--gt-content-max-width); margin-inline: auto; }
      ha-card.guotrace.fixed-height { display:block; height:var(--gt-fixed-height); min-height:0; }
      .fixed-height .card-shell { display:flex; flex-direction:column; height:100%; min-height:0;
        overflow-y:auto; overflow-x:hidden; overscroll-behavior-y:auto; scrollbar-width:thin; }
      .fixed-height .card-shell > * { flex-shrink:0; min-width:0; }
      .fixed-height .card-shell:focus-visible { outline:2px solid var(--gt-accent); outline-offset:-3px; }
      .fixed-height .overview-foot { margin-top:auto; }
      .card-header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; padding: calc(var(--gt-card-padding) + 2px) var(--gt-card-padding) 11px; }
      .brand { min-width: 0; display: flex; align-items: center; gap: 11px; }
      .brand-logo-wrap { width: 42px; height: 42px; flex: none; position: relative; display: grid; place-items: center; border-radius: 13px; background: linear-gradient(145deg, color-mix(in srgb, var(--gt-accent) 12%, transparent), color-mix(in srgb, #27d7df 14%, transparent)); }
      .brand-logo { width: 38px; height: 38px; object-fit: contain; }
      .brand-fallback { display: none; font-size: 24px; }
      .brand-logo-wrap.failed .brand-logo { display: none; }
      .brand-logo-wrap.failed .brand-fallback { display: inline; }
      .brand-copy { min-width: 0; display: flex; flex-direction: column; line-height: 1.25; }
      .brand-copy strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: calc(19px * var(--gt-font-scale)); letter-spacing: .01em; }
      .brand-copy small { margin-top: 3px; color: var(--gt-muted); font-size: calc(11px * var(--gt-font-scale)); }
      .header-actions, .refresh-actions { display: flex; flex-wrap: wrap; min-width: 0; max-width: 100%; align-items: center; gap: 7px; }
      .single-account { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--gt-muted); font-size: 12px; }
      .account-select select { max-width: min(340px, 48cqi); height: 36px; border: 1px solid var(--gt-border); border-radius: 11px; padding: 0 6px 0 10px; color: var(--primary-text-color); background: var(--secondary-background-color, transparent); text-overflow: ellipsis; }
      .visibility { display:flex; flex-wrap:wrap; gap:4px; margin:4px var(--gt-card-padding) 10px; }
      .visibility button { background:transparent; color:var(--gt-muted); font-size:calc(13px * var(--gt-font-scale)); padding:7px 10px; cursor:pointer; border:0; border-radius:9px; }
      .visibility button[aria-pressed="true"] { color:var(--gt-accent); background:var(--gt-accent-soft); font-weight:600; }
      .visibility b { font-variant-numeric:tabular-nums; }
      .scope-help { color:var(--gt-muted); font-size:12px; line-height:1.5; margin:0 var(--gt-card-padding) 10px; }
      .refresh { min-height: 38px; max-width: 100%; padding: 0 10px; border: 1px solid transparent; border-radius: 11px;
        display: inline-flex; align-items: center; justify-content: center; gap: 5px; color: var(--gt-accent);
        background: var(--gt-accent-soft); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
      .refresh + .refresh { background: transparent; border-color: var(--gt-border); color: var(--primary-text-color); }
      .refresh span { font: 20px/1 Arial, sans-serif; }
      .refresh:hover:not(:disabled) { border-color: var(--gt-accent); }
      .refresh.loading span { animation: gt-spin 1s linear infinite; }
      @container (max-width: 455px) {
        .header-actions:has(.refresh + .refresh) { width: 100%; }
        .header-actions:has(.refresh + .refresh) .account-select,
        .header-actions:has(.refresh + .refresh) .account-select select { width: 100%; max-width: 100%; }
        .refresh-actions:has(.refresh + .refresh) { width: 100%; }
        .refresh-actions:has(.refresh + .refresh) .refresh { flex: 1 0 auto; padding: 0 5px; }
      }
      .refresh:disabled { opacity: .6; cursor: wait; }
      .status-strip { display: flex; gap: 8px; overflow-x: auto; padding: 5px var(--gt-card-padding) 13px; scrollbar-width: none; scroll-snap-type: x proximity; }
      .filter-wrap .status-strip { flex-wrap: wrap; overflow-x: visible; scroll-snap-type: none; }
      .status-strip::-webkit-scrollbar { display: none; }
      .status-chip { min-height: 40px; flex: none; scroll-snap-align: start; display: inline-flex; align-items: center; gap: 5px; padding: 0 11px; border: 1px solid transparent; border-radius: 12px; color: var(--primary-text-color); background: var(--secondary-background-color, rgba(120,120,120,.08)); cursor: pointer; font-size: calc(14px * var(--gt-font-scale)); }
      .status-chip b { color: var(--gt-muted); font-size: calc(12px * var(--gt-font-scale)); font-variant-numeric: tabular-nums; }
      .status-chip.selected { color: var(--gt-accent); border-color: color-mix(in srgb, var(--gt-accent) 30%, transparent); background: var(--gt-accent-soft); }
      .status-chip.selected b { color: inherit; }
      .chip-icon { font-weight: 800; }
      .parcel-scroll { min-width:0; padding: 0 var(--gt-card-padding) calc(var(--gt-card-padding) + 2px); }
      .scroll-card .parcel-scroll, .scroll-auto .parcel-scroll { max-height:var(--gt-card-height); overflow-y:auto; overscroll-behavior-y:auto; }
      @media (pointer:coarse), (max-width:700px) {
        .scroll-auto .parcel-scroll { max-height:none; overflow:visible; }
      }
      .parcel-title-row:empty { display:none; }
      .more-parcels, .more-orders { width:100%; display:block; padding:10px; min-height:42px; margin-top:8px;
        color:var(--gt-accent); font-size:13px; cursor:pointer; border:1px solid var(--gt-border); border-radius:12px; background:transparent; }
      .more-parcels:hover, .more-orders:hover { background:var(--gt-accent-soft); }
      .sync-notices { margin:0 var(--gt-card-padding) 8px; }
      .sync-notices summary { cursor:pointer; color:var(--warning-color,#bc7900); font-size:13px; padding:6px 0; }
      .sync-notices.browser-limits summary { color:var(--gt-muted); }
      .account-settings { color:var(--primary-color); white-space:nowrap; text-underline-offset:3px; }
      .sync-notices .inline-warning { margin:4px 0; }
      .order-note { margin: 0 var(--gt-card-padding) 12px; padding: 10px 12px; border-radius: 12px; background: var(--gt-accent-soft); font-size: calc(13px * var(--gt-font-scale)); overflow-wrap: anywhere; }
      .order-note summary { cursor: pointer; font-weight: 600; }
      .order-note small { display: block; color: var(--gt-muted); margin-top: 4px; }
      .order-item { display: flex; align-items: center; gap: 10px; padding: 10px 0; }
      .order-item div { min-width: 0; flex: 1; }
      .order-item button { border: 0; background: transparent; color: var(--gt-accent); min-height: 36px; cursor: pointer; }
      .order-item strong { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
      .order-item img { width: 50px; height: 50px; border-radius: 9px; object-fit: cover; flex: none; }
      .inline-warning { margin: 0 var(--gt-card-padding) 9px; padding: 8px 10px; border-radius: 9px; color: var(--warning-color, #ba7500); background: color-mix(in srgb, var(--warning-color, #f5a623) 12%, transparent); font-size: calc(12px * var(--gt-font-scale)); }
      .parcel-group { position: relative; padding-left: 17px; }
      .parcel-group + .parcel-group { margin-top: 15px; }
      .parcel-group::before { content: ""; position: absolute; left: 5px; top: 31px; bottom: -18px; width: 2px; border-radius: 2px; background: color-mix(in srgb, var(--gt-accent) 22%, transparent); }
      .parcel-group:last-child::before { bottom: 8px; }
      .without-group-heading .parcel-group { padding-left: 0; }
      .without-group-heading .parcel-group::before { display: none; }
      .group-heading { position: relative; min-height: 34px; display: flex; align-items: center; gap: 7px; padding-bottom: 8px; }
      .group-dot { position: absolute; left: -17px; width: 12px; height: 12px; display: grid; place-items: center; border: 3px solid var(--gt-surface); border-radius: 50%; color: #fff; background: var(--gt-accent); font-size: 0; box-shadow: 0 0 0 2px color-mix(in srgb, var(--gt-accent) 32%, transparent); }
      .group-heading h3 { margin: 0; font-size: calc(15px * var(--gt-font-scale)); }
      .group-heading b { color: var(--gt-accent); font-size: calc(13px * var(--gt-font-scale)); font-variant-numeric: tabular-nums; }
      .parcel-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--gt-min-item-width)), 1fr)); justify-content: start; gap: var(--gt-item-gap); }
      .columns-0 .parcel { width: 100%; max-width: var(--gt-max-item-width); }
      .columns-1 .parcel-grid { grid-template-columns: minmax(0, 1fr); }
      .layout-list .parcel-grid { grid-template-columns: minmax(0, 1fr) !important; }
      .layout-list .parcel { max-width: none; }
      .layout-auto.columns-2 .parcel-grid, .layout-grid.columns-2 .parcel-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .layout-auto.columns-3 .parcel-grid, .layout-grid.columns-3 .parcel-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .layout-auto.columns-4 .parcel-grid, .layout-grid.columns-4 .parcel-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
      .parcel { min-width: 0; display: flex; align-items: flex-start; gap: 12px; padding: 12px; border: 1px solid var(--gt-border); border-radius: var(--gt-border-radius); background: var(--gt-custom-item-background, color-mix(in srgb, var(--gt-surface) 96%, var(--primary-text-color) 4%)); box-shadow: 0 2px 8px rgba(0,0,0,.035); }
      .parcel-image { width: min(var(--gt-image-size), 25cqi); height: min(var(--gt-image-size), 25cqi); flex: none; position: relative; display: grid; place-items: center; overflow: hidden; border: 1px solid var(--gt-border); border-radius: min(13px, var(--gt-border-radius)); background: linear-gradient(145deg, var(--secondary-background-color, #f1f4f7), var(--gt-accent-soft)); }
      .parcel-image img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; background: var(--gt-surface); }
      .fit-contain .parcel-image img { object-fit: contain; }
      .image-top .parcel { display: grid; grid-template-columns: minmax(0, 1fr); }
      .image-top .parcel-image { width: 100%; height: clamp(120px, 28cqi, 220px); }
      .parcel-image { font-size: calc(var(--gt-image-size) * .36); }
      .parcel-content { min-width: 0; flex: 1; }
      .parcel-title-row { min-height: 22px; display: flex; align-items: center; gap: 7px; }
      .status-label { flex: none; display: inline-flex; align-items: center; gap: 4px; color: var(--gt-accent); font-size: calc(13px * var(--gt-font-scale)); font-weight: 700; }
      .status-label i { width: 18px; height: 18px; display: grid; place-items: center; border-radius: 6px; color: #fff; background: var(--gt-accent); font-style: normal; font-size: 11px; }
      .latest-time { margin-left: auto; color: var(--gt-muted); font-size: calc(10px * var(--gt-font-scale)); white-space: nowrap; }
      .parcel h4 { display: -webkit-box; margin: 7px 0 5px; overflow: hidden; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: var(--gt-title-lines); font-size: calc(15px * var(--gt-font-scale)); line-height: 1.35; font-weight: 650; }
      .meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; overflow: hidden; }
      .carrier { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--gt-muted); font-size: calc(12px * var(--gt-font-scale)); }
      .meta-pill { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 2px 6px; border-radius: 6px; color: var(--gt-muted); background: var(--secondary-background-color, rgba(120,120,120,.08)); font-size: calc(10px * var(--gt-font-scale)); }
      .latest-event { display: -webkit-box; margin: 7px 0 0; overflow: hidden; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: var(--gt-event-lines); color: var(--primary-text-color); font-size: calc(12px * var(--gt-font-scale)); line-height: 1.42; }
      .events-unlimited .latest-event { display: block; }
      .latest-event small { display: block; margin-top: 2px; color: var(--gt-muted); }
      .eta { min-width: 0; display: flex; align-items: center; gap: 3px; color: var(--gt-muted); font-size: calc(10px * var(--gt-font-scale)); }
      .eta strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--gt-accent); font-size: calc(11px * var(--gt-font-scale)); }
      .pickup { margin-top: 9px; min-height: 34px; display: flex; align-items: center; gap: 7px; padding: 6px 8px; border-radius: 10px; color: var(--primary-text-color); background: var(--gt-accent-soft); font-size: 12px; }
      .pickup-icon { color: var(--gt-accent); font-weight: 800; }
      .pickup { flex-wrap:wrap; }
      .pickup small { flex-basis:100%; color:var(--secondary-text-color); line-height:1.5; font-size:12px; }
      .pickup span:nth-child(2) { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .pickup strong { margin-left: auto; color: var(--gt-accent); font-size: 16px; letter-spacing: .08em; white-space: nowrap; }
      .copy-pickup { position:relative;z-index:2;cursor:pointer;border:0;background:none;margin-left:auto;padding:3px;user-select:text;max-width:100%; }
      .copy-pickup strong { white-space:normal;overflow-wrap:anywhere;user-select:text;-webkit-user-select:text; }
      .inline-warning .gt-login { color:inherit; border:none; font:inherit; font-weight:650; background:none; cursor:pointer; text-decoration:underline; padding:4px; }
      .gt-logins a { color:var(--gt-accent); text-decoration:none; display:inline-flex; align-items:center; min-height:38px; }
      .gt-logins .gt-buttons { margin-top:8px; }
      .gt-logins .gt-buttons a { padding:2px 12px; border-radius:10px; font-weight:600; background:var(--gt-accent-soft); }
      .gt-logins .gt-target { font-weight:650; }
      .gt-logins p,.gt-logins summary { overflow-wrap:anywhere; }
      .gt-desk { font-size:14px; line-height:1.55; color:var(--primary-text-color); }
      .gt-desk nav,.gt-buttons,.gt-line { display:flex; align-items:center; flex-wrap:wrap; gap:8px; }
      .gt-desk nav { display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr); gap:4px; padding-bottom:12px; border-bottom:1px solid var(--gt-border); }
      .gt-desk button,.collect-toggle { border:1px solid var(--gt-border); background:transparent; color:var(--gt-accent); border-radius:10px; padding:9px 12px; cursor:pointer; font:inherit; min-height:40px; }
      .gt-desk nav button { padding:7px 1px; font-size:13px; }
      .gt-desk button[aria-pressed=true],.gt-desk .gt-main,.collect-toggle { background:var(--gt-accent-soft); font-weight:650; }
      .gt-desk details,.gt-personal { padding:12px; margin-block:10px; background:var(--gt-surface); border:1px solid var(--gt-border); border-radius:14px; }
      .gt-lookup select { background:var(--gt-surface); color:inherit; border:1px solid var(--gt-border); border-radius:9px; padding:8px; min-height:40px; }
      .gt-personal .timeline:not(:empty) { margin-top:12px; overflow-wrap:anywhere; }
      .gt-personal .gt-waybill { user-select:text; -webkit-user-select:text; font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
      .gt-desk details.gt-feedback { padding:10px; background:var(--card-background-color); }
      .gt-desk .gt-feedback textarea { font:13px/1.6 monospace; resize:vertical; margin:10px 0; }
      .gt-feedback small { margin-top:8px; }
      .gt-desk summary { font-weight:650; cursor:pointer; }
      .gt-desk details[open] summary { margin-bottom:10px; }
      .gt-desk p,.gt-desk small,.collect-hint { font-size:13px; color:var(--secondary-text-color); }
      .gt-desk label,.gt-desk small { display:block; }
      .gt-desk input,.gt-desk textarea { width:100%; min-height:42px; margin:5px 0 10px; padding:9px; font-size:16px; border:1px solid var(--gt-border); border-radius:8px; background:var(--card-background-color); color:inherit; box-sizing:border-box; }
      .gt-fields { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(205px,100%),1fr)); gap:4px 12px; margin-top:10px; }
      .gt-line { justify-content:space-between; padding-block:9px; overflow-wrap:anywhere; }
      .gt-line + .gt-line { border-top:1px solid var(--gt-border); }
      .gt-line span { min-width:0; flex:1; }
      .gt-personal .copy-pickup { font-size:19px; background:var(--gt-accent-soft); }
      .gt-message:not(:empty) { position:sticky; bottom:0; padding:10px; font-weight:600; }
      .gt-metrics,.gt-chart { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:6px; text-align:center; margin:16px 0; font-size:12px; }
      .gt-metrics div { padding:12px 2px; border-radius:12px; background:var(--gt-accent-soft); }
      .gt-metrics b { display:block; color:var(--gt-accent); font-size:22px; }
      .gt-chart { grid-template-columns:repeat(7,minmax(0,1fr)); align-items:end; }
      .gt-chart i { display:block; width:60%; max-width:28px; margin:6px auto; border-radius:6px 6px 2px 2px; background:var(--gt-accent); }
      .gt-desk a { color:var(--gt-accent); }
      .collect-toggle { margin-top:14px; }
      .collect-hint { display:block; margin-block:5px; }
      .manage-bar .pickup-list-open { background:var(--gt-accent-soft); font-weight:650; }
      .pickup-station { border:1px solid var(--gt-border); border-radius:15px; overflow:hidden; margin:10px 0; }
      .pickup-station h4,.pickup-ticket { display:flex; align-items:center; justify-content:space-between; gap:10px; padding:11px 14px; margin:0; overflow-wrap:anywhere; }
      .pickup-station h4 { background:var(--gt-accent-soft); font-size:16px; }
      .pickup-station small { flex:none; font-weight:500; }
      .pickup-ticket { flex-wrap:wrap; font-size:13px; color:var(--secondary-text-color); }
      .pickup-ticket + .pickup-ticket { border-top:1px dashed var(--gt-border); }
      .pickup-ticket .copy-pickup { color:var(--gt-accent); min-height:42px; font-size:22px; letter-spacing:.05em; font-variant-numeric:tabular-nums; }
      .pickup-tip { text-align:center; font-size:12px; color:var(--secondary-text-color); }
      .timeline-open { position:relative; z-index:2; display:flex; align-items:center; gap:6px; width:100%; margin-top:8px;
        padding:8px 0 0; min-height:38px; background:none; color:var(--gt-accent); cursor:pointer; font-size:13px;
        border:0; border-top:1px dashed var(--gt-border); text-align:left; }
      .timeline-open span { margin-left:auto; font-size:20px; }
      .timeline-open small { flex:none; color:var(--gt-muted); }
      .timeline { margin-top:16px; border-top:1px solid var(--gt-border); overflow-wrap:anywhere; }
      .timeline h3 { display:flex; flex-wrap:wrap; align-items:center; gap:10px; font-size:16px; margin:18px 0; }
      .timeline h3 span { font-weight:normal; font-size:12px; color:var(--gt-muted); }
      .courier-check { display:flex; gap:10px; align-items:center; flex-wrap:wrap; padding:14px; border-radius:12px; background:var(--gt-accent-soft); }
      .courier-check small { width:100%; line-height:1.6; color:var(--gt-muted); }
      .courier-check select,.courier-check button { border-radius:10px; padding:9px; font:inherit; color:var(--primary-text-color); background:var(--card-background-color); border:1px solid var(--gt-border); }
      .courier-check button { color:white; background:var(--gt-accent); border:none; cursor:pointer; margin-left:auto; }
      .courier-check button:disabled { opacity:.5; cursor:default; }
      .timeline .trace-note { color:var(--gt-muted); margin:10px 0 18px; }
      .trace-retry { border:none; background:var(--gt-accent-soft); color:var(--gt-accent); cursor:pointer; padding:7px 14px; border-radius:10px; }
      .timeline ol { margin: 0 0 4px 5px; padding: 0 0 0 18px; border-left: 1px solid color-mix(in srgb, var(--gt-accent) 25%, transparent); list-style: none; }
      .timeline li { position: relative; padding: 0 0 12px 2px; }
      .timeline li::before { content: ""; position: absolute; left: -23px; top: 3px; width: 8px; height: 8px; border: 2px solid var(--gt-surface); border-radius: 50%; background: var(--gt-muted); box-shadow: 0 0 0 1px var(--gt-border); }
      .timeline li.latest::before { background: var(--gt-accent); }
      .timeline time, .timeline small { color: var(--gt-muted); font-size: 12px; }
      .timeline p { margin: 4px 0; font-size: 14px; line-height: 1.65; }
      .timeline li.latest time { color: var(--gt-accent); font-weight: 600; }
      .timeline li.latest p { font-weight: 600; }
      .message-state { min-height: 210px; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 26px; text-align: center; }
      .message-state > div { width: 60px; height: 60px; display: grid; place-items: center; border-radius: 20px; background: var(--gt-accent-soft); font-size: 30px; }
      .message-state h3 { margin: 13px 0 4px; font-size: 15px; }
      .message-state p { max-width: 350px; margin: 0; color: var(--gt-muted); font-size: 12px; line-height: 1.5; }
      .retry { min-height: 40px; margin-top: 14px; padding: 0 16px; border: 0; border-radius: 12px; color: #fff; background: var(--gt-accent); cursor: pointer; }
      .limit-note { padding: 0 16px 13px; color: var(--gt-muted); text-align: center; font-size: 10px; }
      .skeleton-list { display: grid; gap: 10px; }
      .skeleton { height: 104px; display: flex; gap: 12px; padding: 12px; border-radius: 15px; background: var(--secondary-background-color, rgba(120,120,120,.08)); }
      .skeleton i, .skeleton b { display: block; border-radius: 9px; background: linear-gradient(90deg, transparent, color-mix(in srgb, var(--primary-text-color) 8%, transparent), transparent), color-mix(in srgb, var(--primary-text-color) 7%, transparent); background-size: 240% 100%; animation: gt-shimmer 1.5s infinite; }
      .skeleton i { width: 76px; height: 76px; flex: none; }
      .skeleton span { flex: 1; }
      .skeleton b { height: 11px; margin-bottom: 12px; }
      .skeleton b:nth-child(1) { width: 42%; }
      .skeleton b:nth-child(2) { width: 78%; }
      .skeleton b:nth-child(3) { width: 62%; }
      .compact .parcel { padding: 9px; gap: 9px; }
      .compact .parcel h4 { margin-top: 4px; }
      .compact .latest-event { margin-top: 4px; }
      .compact .pickup { margin-top: 5px; }
      button:focus-visible, select:focus-visible, summary:focus-visible { outline: 2px solid var(--gt-accent); outline-offset: 2px; }
      .size-compact.layout-auto.columns-2 .parcel-grid, .size-compact.layout-grid.columns-2 .parcel-grid,
      .size-compact.layout-auto.columns-3 .parcel-grid, .size-compact.layout-grid.columns-3 .parcel-grid,
      .size-compact.layout-auto.columns-4 .parcel-grid, .size-compact.layout-grid.columns-4 .parcel-grid,
      .size-narrow.layout-auto .parcel-grid, .size-narrow.layout-grid .parcel-grid,
      .size-tiny.layout-auto .parcel-grid, .size-tiny.layout-grid .parcel-grid { grid-template-columns: minmax(0, 1fr); }
      .size-medium.layout-auto.columns-3 .parcel-grid, .size-medium.layout-grid.columns-3 .parcel-grid,
      .size-medium.layout-auto.columns-4 .parcel-grid, .size-medium.layout-grid.columns-4 .parcel-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .size-narrow .card-header, .size-tiny .card-header { padding-inline: min(var(--gt-card-padding), 12px); }
      .size-narrow .status-strip, .size-narrow .parcel-scroll,
      .size-tiny .status-strip, .size-tiny .parcel-scroll { padding-inline: min(var(--gt-card-padding), 10px); }
      .size-narrow .brand-logo-wrap, .size-tiny .brand-logo-wrap { width: 38px; height: 38px; }
      .size-narrow .brand-logo, .size-tiny .brand-logo { width: 35px; height: 35px; }
      .size-narrow .visibility button, .size-tiny .visibility button { font-size:12px; padding:7px 5px; }
      .size-narrow .parcel, .size-tiny .parcel { gap: 9px; padding: 10px; }
      .size-narrow .parcel-image { width: min(var(--gt-image-size), 68px); height: min(var(--gt-image-size), 68px); }
      .size-narrow .eta, .size-tiny .eta { display: none; }
      .size-narrow .latest-time, .size-tiny .latest-time { max-width: 74px; overflow: hidden; text-overflow: ellipsis; }
      .size-tiny.image-auto .parcel { display: grid; grid-template-columns: minmax(0, 1fr); }
      .size-tiny.image-auto .parcel-image { width: 100%; height: clamp(110px, 42cqi, 150px); }
      .size-tiny .card-header { align-items: flex-start; }
      .size-tiny .header-actions { width: 100%; justify-content: space-between; }
      @container (max-width: 699px) {
        .layout-auto.columns-2 .parcel-grid, .layout-grid.columns-2 .parcel-grid,
        .layout-auto.columns-3 .parcel-grid, .layout-grid.columns-3 .parcel-grid,
        .layout-auto.columns-4 .parcel-grid, .layout-grid.columns-4 .parcel-grid { grid-template-columns: minmax(0, 1fr); }
      }
      @container (min-width: 700px) and (max-width: 999px) {
        .layout-auto.columns-3 .parcel-grid, .layout-grid.columns-3 .parcel-grid,
        .layout-auto.columns-4 .parcel-grid, .layout-grid.columns-4 .parcel-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
      @container (min-width: 1000px) and (max-width: 1279px) {
        .layout-auto.columns-4 .parcel-grid, .layout-grid.columns-4 .parcel-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      }
      @container (max-width: 420px) {
        .card-header { padding-inline: min(var(--gt-card-padding), 12px); }
        .status-strip, .parcel-scroll { padding-inline: min(var(--gt-card-padding), 10px); }
        .brand-logo-wrap { width: 38px; height: 38px; }
        .brand-logo { width: 35px; height: 35px; }
        .account-select select { max-width: 56cqi; }
        .parcel { gap: 9px; padding: 10px; }
        .eta { display: none; }
        .latest-time { max-width: 74px; overflow: hidden; text-overflow: ellipsis; }
      }
      @container (max-width: 300px) {
        .image-auto .parcel { display: grid; grid-template-columns: minmax(0, 1fr); }
        .image-auto .parcel-image { width: 100%; height: clamp(110px, 42cqi, 150px); }
        .card-header { align-items: flex-start; }
        .header-actions { width: 100%; justify-content: space-between; }
      }
      .parcel { position: relative; }
      .parcel-open { position: absolute; inset: 0; border: 0; border-radius: inherit; background: transparent; cursor: pointer; z-index: 1; }
      .parcel-open:hover { background: color-mix(in srgb, var(--gt-accent) 5%, transparent); }
      .status-exception .status-label, .reason { color: var(--error-color, #df5647); }
      .status-exception .status-label i { background: var(--error-color, #df5647); }
      .status-ready_for_pickup .status-label, .overview [data-status="ready_for_pickup"]:not(.selected) { color: var(--success-color, #19936b); }
      .status-ready_for_pickup .status-label i { background: var(--success-color, #19936b); }
      .status-unknown .status-label, .overview [data-status="unknown"]:not(.selected) { color: var(--warning-color, #c98423); }
      .status-unknown .status-label i { background: var(--warning-color, #c98423); }
      .overview [data-status="exception"]:not(.selected) { color: var(--error-color, #df5647); }
      .overview .status-strip { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,74px),1fr)); gap:4px; overflow:visible; scroll-snap-type:none; }
      .overview .status-chip { align-items: center; justify-content: center; gap: 2px; flex-direction: column-reverse; min-width: 0; padding: 5px 0; font-size: 12px; line-height: 1.25; }
      .overview .status-chip b { font-size:17px; white-space:nowrap; }
      .overview [data-status=pending_shipment] b { font-size:12px; }
      .overview .chip-icon { display:none; }
      .overview .status-chip span { white-space: nowrap; }
      .overview .parcel-scroll { scrollbar-width: thin; }
      .overview-foot, .detail-bar { display:flex; gap:8px; justify-content:space-between; align-items:center; }
      .overview-foot { padding: 0 calc(var(--gt-card-padding) + 4px) 3px; border-top: 1px solid var(--gt-border); font-size: 13px; }
      .overview-foot a, .history-link, .detail-bar button { color:var(--gt-accent); background:none; border:0; padding:0; min-height:38px; display:inline-flex; align-items:center; cursor:pointer; text-decoration:none; }
      .history-link, .overview-foot span, .muted { color:var(--gt-muted); }
      .quiet { color:var(--gt-muted); text-align:center; font-size:14px; padding:18px 8px; }
      .tools { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin: 5px var(--gt-card-padding) 10px; }
      .tools input, .tools select, .health summary { height:38px; border:1px solid var(--gt-border); color:var(--primary-text-color); background:var(--secondary-background-color, transparent); border-radius:10px; padding:0 10px; font:inherit; font-size:13px; }
      .tools input { flex:1 1 190px; min-width:100px; max-width:100%; }
      .tools select { max-width:100%; }
      .health { min-width:0; }
      .health[open] { flex-basis:100%; }
      .health summary { line-height:36px; cursor:pointer; }
      .health ul { margin:6px 0; padding:0; }
      .health li { display:flex; flex-wrap:wrap; justify-content:space-between; padding:6px; gap:6px; font-size:13px; overflow-wrap:anywhere; }
      .health li span { color:var(--gt-muted); }
      .health .pdd-sync { flex-basis:100%; line-height:1.5; }
      .reason, .muted { margin:5px 0; font-size:13px; }
      .parcel-detail { width:min(640px,94vw); max-width:94vw; max-height:86dvh; overflow:auto; overscroll-behavior:contain; padding:0 16px 16px; color:var(--primary-text-color); border:1px solid var(--gt-border); border-radius:20px; --gt-title-lines:20; --gt-event-lines:50; --gt-font-scale:1; --gt-image-size:76px; }
      .manage-bar { display:flex; flex-wrap:wrap; gap:6px; padding:0 var(--gt-card-padding) 8px; }
      .manage-bar button, .hide-one, .manage-body button, .note-box button { background:transparent; color:var(--gt-accent); border:1px solid var(--gt-border);
        border-radius:10px; padding:7px 12px; font:inherit; font-size:13px; cursor:pointer; min-height:36px; }
      .manage-bar button:hover, .hide-one:hover { background:var(--gt-accent-soft); }
      .hide-one { margin-top:12px; }
      .watch-id { margin-top:12px; font-size:13px; color:var(--gt-muted); line-height:1.5; }
      .watch-id summary { cursor:pointer; padding:6px 0; }
      .watch-id p { margin:4px 0 8px; }
      .watch-id div { display:flex; align-items:center; flex-wrap:wrap; gap:6px; }
      .watch-id input { min-width:0; flex:1 1 230px; padding:9px; border:1px solid var(--gt-border); border-radius:8px; color:inherit; background:var(--gt-surface); }
      .watch-id button { color:var(--gt-accent); background:var(--gt-accent-soft); border:0; border-radius:8px; min-height:36px; cursor:pointer; }
      .parcel-note { margin:5px 0; font-size:calc(13px * var(--gt-font-scale)); line-height:1.5; overflow-wrap:anywhere;
        display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; }
      .parcel-note b { color:var(--gt-accent); font-size:.9em; margin-right:6px; }
      .note-box { margin-top:14px; padding:12px; background:var(--gt-accent-soft); border-radius:12px; font-size:14px; }
      .note-box [hidden], .note-box :empty:is(p,small) { display:none; }
      .note-read, .note-actions { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
      .note-read div { flex:1 1 110px; }
      .note-read p { margin:0; flex-basis:100%; line-height:1.55; overflow-wrap:anywhere; }
      .note-box small { display:block; font-size:12px; margin-top:4px; color:var(--gt-muted); }
      .note-box input[type="text"] { display:block; width:100%; min-width:0; margin:8px 0; padding:10px; font:inherit; font-size:16px;
        background:var(--gt-surface); color:inherit; border:1px solid var(--gt-border); border-radius:8px; }
      .note-mode { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(112px,100%),1fr)); gap:6px;
        margin:12px 0; border:0; padding:0; min-width:0; }
      .note-mode legend { padding:0; margin-bottom:6px; }
      .note-mode label { display:flex; align-items:center; justify-content:center; gap:5px; cursor:pointer;
        background:var(--gt-surface); border:1px solid var(--gt-border); font-size:13px; min-height:42px; border-radius:9px; }
      .note-mode input { margin:0; width:15px; height:15px; accent-color:var(--gt-accent); }
      .note-mode label:has(:checked) { border-color:var(--gt-accent); font-weight:600; }
      .note-mode label:focus-within { outline:2px solid var(--gt-accent); outline-offset:1px; }
      .note-actions { justify-content:flex-end; gap:6px; }
      .note-actions button { padding-inline:10px; }
      .note-actions .note-clear { margin-right:auto; color:var(--error-color,#d64c48); }
      .note-actions .note-save { color:var(--primary-text-color); font-weight:600; background:var(--gt-surface); }
      .note-box button:disabled { opacity:.55; cursor:wait; }
      .follow-star { flex:none; position:relative; z-index:2; padding:0; width:32px; height:32px; border:0;
        border-radius:50%; background:transparent; color:var(--gt-muted); font-size:22px; cursor:pointer; }
      .follow-star[aria-pressed=true] { color:#c48108; background:rgba(240,168,40,.14); }
      .follow-panel { margin:14px 0 4px; font-size:14px; padding:12px; border:1px solid var(--gt-border); border-radius:12px; }
      .follow-panel small,.follow-tip { color:var(--gt-muted); font-size:12px; line-height:1.6; }
      .follow-panel [role=status] { color:var(--gt-accent); font-size:13px; }
      .follow-row { display:flex; align-items:center; flex-wrap:wrap; gap:6px; margin:8px 0; }
      .follow-row span { flex:1 1 105px; overflow-wrap:anywhere; }
      .follow-row button { min-height:38px; background:transparent; color:var(--gt-accent); border:1px solid var(--gt-border);
        padding:6px 10px; border-radius:10px; cursor:pointer; font:inherit; font-size:13px; }
      .follow-row button[aria-pressed=true],.manage-bar .filter-followed[aria-pressed=true] { background:var(--gt-accent-soft); border-color:var(--gt-accent); }
      .follow-row[aria-busy=true],.follow-star:disabled { opacity:.55; pointer-events:none; }
      .manage-body { font-size:14px; overflow-wrap:anywhere; }
      .manage-body p { margin:4px 0 12px; color:var(--gt-muted); line-height:1.6; }
      .manage-body label { display:flex; gap:10px; align-items:center; padding:12px 0; border-bottom:1px solid var(--gt-border); cursor:pointer; }
      .manage-body input { width:18px; height:18px; flex:none; accent-color:var(--gt-accent); }
      .manage-body small { display:block; margin-top:4px; color:var(--gt-muted); }
      .manage-body footer { position:sticky; bottom:-16px; padding:12px 0; display:flex; justify-content:flex-end; gap:10px; }
      .manage-body .apply { background:var(--gt-accent-soft); font-weight:600; }
      .manage-body .apply:disabled { opacity:.5; cursor:default; }
      .manage-body .manage-error { color:var(--error-color,#d64c48); }
      .parcel-detail::backdrop { background:rgba(0,0,0,.5); }
      /* Preserve the theme tint over an opaque base, including bars above scrolling text. */
      .parcel-detail, .parcel-detail .detail-bar, .parcel-detail .manage-body footer, .parcel-detail .gt-message:not(:empty) {
        background-color:var(--gt-dialog-base, #fff);
        background-image:linear-gradient(var(--gt-surface), var(--gt-surface));
      }
      .detail-bar { position:sticky; top:0; z-index:3; padding:6px 0; }
      .detail-bar button { font-size:26px; width:38px; justify-content:center; }
      .parcel-detail .parcel { display:flex; align-items:flex-start; gap:14px; background:none; border:none; padding:0; }
      .parcel-detail .parcel-content { flex:1; min-width:0; overflow-wrap:anywhere; }
      @media (max-width: 400px) { .parcel-detail .parcel { flex-direction:column; } }
      .parcel-detail .parcel-image { width:76px; height:76px; flex:none; border-radius:14px; }
      .parcel-detail .parcel-image img { object-fit:contain; }
      .parcel-detail .parcel h4, .parcel-detail .latest-event { display:block; overflow:visible; }
      .parcel-detail .parcel-title-row { flex-wrap:wrap; }
      @container (max-width: 420px) {
        .overview .status-strip:has(.status-chip:nth-child(5)) { grid-template-columns:repeat(auto-fit,minmax(min(100%,86px),1fr)); }
        .overview .status-chip { font-size:11px; }
        .overview .status-chip b { font-size:15px; }
        .overview [data-status=pending_shipment] b { font-size:11px; }
        .overview .brand-copy strong { font-size:16px; }
        .overview .card-header { gap:6px; }
      }
      .gt-map-layout { display:grid; grid-template-columns:minmax(0,min(var(--map-width),calc(100% - 310px))) minmax(0,1fr); gap:14px; padding:0 var(--gt-card-padding) var(--gt-card-padding); }
      .gt-map-layout .parcel:has(.gt-locate:not(:disabled)) { cursor:pointer; }
      .gt-map { display:flex; flex-direction:column; min-width:0; height:var(--map-height); border:1px solid var(--gt-border); border-radius:var(--gt-border-radius); overflow:hidden; background:var(--gt-surface); }
      .gt-map header, .gt-map-info, .gt-map-key:not([hidden]) { display:flex; align-items:center; flex-wrap:wrap; padding:12px 15px; gap:8px; }
      .gt-map header { justify-content:space-between; font-size:15px; }
      .gt-map-count, .gt-map-key, .gt-map-info small { font-size:12px; color:var(--gt-muted); }
      .gt-map-stage { position:relative; flex:1; min-height:128px; background:var(--gt-accent-soft); }
      .gt-map-stage canvas { position:absolute; inset:0; width:100%; height:100%; touch-action:pan-y pinch-zoom; cursor:grab; }
      .gt-map-stage canvas:active { cursor:grabbing; }
      .gt-map-pins { position:absolute; inset:0; pointer-events:none; overflow:hidden; }
      .gt-pin { position:absolute; display:grid; place-items:center; padding:0; width:var(--diameter); height:var(--diameter);
        background:var(--pin); color:white; border-radius:30%; border:2px solid var(--pin); transform:translate(-50%,-50%);
        cursor:pointer; pointer-events:auto; box-shadow:0 0 0 2px white,0 3px 10px #0d284d47; }
      .gt-pin img { width:100%; height:100%; object-fit:cover; position:absolute; inset:0; border-radius:27%; background:white; }
      .gt-pin.dot { border-radius:50%; width:18px; height:18px; }
      .gt-pin b { position:absolute; top:-9px; right:-9px; padding:2px 5px; border-radius:12px; border:1px solid white;
        background:var(--pin); min-width:20px; font-size:11px; line-height:14px; }
      .gt-pin.gt-cluster { width:var(--diameter); height:var(--diameter); border-radius:50%; border:2px solid white;
        box-shadow:0 0 0 5px color-mix(in srgb,var(--pin) 25%,transparent),0 3px 12px #172b4d44; }
      .gt-cluster img { opacity:.16; border-radius:50%; }
      .gt-pin.gt-cluster b { inset:auto; position:relative; color:white; text-shadow:0 1px 4px #001321; font-size:clamp(12px,calc(var(--diameter)*.4),18px);
        padding:0; background:none; border:0; font-weight:750; }
      .gt-pin.gt-leaf.dot { width:var(--diameter); height:var(--diameter); border-radius:30%; }
      .gt-pin.gt-leaf.dot b { position:static; font-size:14px; border:none; background:none; }
      .gt-pin.gt-more { border:2px solid white; border-radius:50%; background:#165389; color:#fff;
        width:36px; height:36px; font-size:12px; font-weight:700; }
      .gt-map-empty:not([hidden]) { pointer-events:none; position:absolute; left:50%; top:50%; transform:translate(-50%,-50%);
        max-width:80%; padding:9px 14px; background:var(--gt-surface); border:1px solid var(--gt-border);
        color:var(--primary-text-color); border-radius:12px; box-shadow:0 3px 14px #0c24451a; font-size:14px; }
      .gt-pin:hover, .gt-pin:focus-visible { z-index:2; outline:3px solid var(--pin); outline-offset:3px; }
      .gt-map-preview { position:absolute; z-index:5; width:min(300px,calc(100% - 16px)); padding:12px; color:var(--primary-text-color);
        box-shadow:0 8px 30px #001b3940; border:1px solid var(--gt-border); border-radius:14px; background:var(--gt-surface);
        pointer-events:none; max-height:calc(100% - 10px); overflow:hidden; }
      .gt-map-preview > strong { display:block; font-size:13px; color:var(--gt-accent); }
      .gt-map-preview > div { display:flex; gap:10px; align-items:center; margin-top:8px; }
      .gt-map-preview img { flex:none; width:50px; height:50px; border-radius:10px; object-fit:cover; background:white; }
      .gt-map-preview .copy { flex:1; min-width:0; }
      .gt-map-preview b, .gt-map-preview small { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:13px; }
      .gt-map-preview small { font-size:12px; margin-top:3px; color:var(--gt-muted); }
      .gt-map-preview small.estimate { color:var(--gt-accent); }
      .gt-zoom { position:absolute; right:10px; bottom:12px; display:grid; border-radius:11px; overflow:hidden; box-shadow:0 2px 12px #10223826; }
      .gt-zoom button { width:36px; height:36px; font-size:20px; background:var(--gt-surface); color:inherit; border:0; cursor:pointer; }
      .gt-zoom button + button { border-top:1px solid var(--gt-border); }
      .gt-zoom button:disabled { opacity:.68; cursor:default; color:var(--gt-muted); }
      .gt-zoom button:not(:disabled):hover { color:var(--gt-accent); }
      .gt-atlas { position:absolute; bottom:0; left:0; border-radius:0 6px 0 0; background:var(--gt-surface); color:var(--gt-muted); font-size:10px; padding:2px 5px; pointer-events:none; }
      .gt-map-key:not([hidden]) { padding-block:8px; gap:14px; border-bottom:1px solid var(--gt-border); }
      .gt-map-key span::before { display:inline-block; width:21px; border-top:3px solid var(--gt-trace,var(--gt-accent)); content:""; margin:0 5px 3px 0; }
      .gt-map-key span + span::before { border-top:3px dashed var(--gt-plan,#119c87); }
      .gt-map-info > div { flex:1 1 160px; min-width:0; }
      .gt-map-info strong { display:block; font-size:14px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
      .gt-map-info small { display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; margin-top:3px; overflow-wrap:anywhere; }
      .gt-map-info button, .gt-locate { background:var(--gt-accent-soft); border:0; cursor:pointer; color:var(--gt-accent); font-size:13px; padding:7px 10px; border-radius:9px; }
      .gt-map-layout .parcel-scroll { min-width:0; overflow-y:auto; max-height:var(--map-height); padding:1px 5px 2px 1px; scrollbar-width:thin; }
      .gt-map-layout .parcel-grid { grid-template-columns:repeat(var(--gt-map-cols,1),minmax(0,1fr)) !important; }
      .gt-map-layout .parcel { width:100%; max-width:none; container-type:inline-size; }
      .gt-map-layout .parcel-grid { container-type:inline-size; }
      @container (max-width:420px) {
        .gt-map-layout .parcel .parcel-image { width:min(var(--gt-image-size),24cqi); height:min(var(--gt-image-size),24cqi); }
        .image-top .gt-map-layout .parcel .parcel-image { width:100%; height:clamp(110px,42cqi,150px); }
      }
      .gt-map-layout .parcel-title-row { flex-wrap:wrap; }
      .gt-map-layout .eta, .parcel-detail .eta { display:flex; font-size:12px; overflow-wrap:anywhere; }
      .gt-map-layout .eta strong, .parcel-detail .eta strong { white-space:normal; }
      .gt-map-layout .gt-selected { border-color:var(--gt-accent); background:var(--gt-accent-soft); }
      .gt-locate { position:relative; z-index:2; display:inline-flex; align-items:center; gap:5px; margin-top:7px; padding:5px 9px; font-size:12px; }
      .gt-locate:not(:disabled):not(.no-city)::before { content:""; width:8px; height:8px; background:var(--pin); border-radius:50%; }
      .gt-locate:disabled { cursor:default; background:none; padding-left:0; color:var(--gt-muted); }
      .manage-bar .gt-map-switch { background:var(--gt-accent-soft); font-weight:650; }
      @container (max-width:850px) {
        .gt-map-layout { grid-template-columns:minmax(0,1fr); padding-inline:min(var(--gt-card-padding),10px); }
        .gt-map { height:clamp(380px,var(--map-height), min(62dvh,480px)); }
        .gt-map-layout .parcel-scroll { overflow:visible; max-height:none; padding:0; }
      }
      @container (max-width:480px) {
        .gt-map header, .gt-map-info, .gt-map-key:not([hidden]) { padding:8px 9px; gap:6px; }
        .gt-map-count, .gt-map-key { font-size:11px; }
        .gt-map-key span::before { width:13px; }
        .gt-map-info > div { flex-basis:100%; }
      }
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; }
      }
      @keyframes gt-spin { to { transform: rotate(360deg); } }
      @keyframes gt-shimmer { from { background-position: 200% 0; } to { background-position: -40% 0; } }
    `;
  }
}

if (!customElements.get(CARD_TAG)) customElements.define(CARD_TAG, GuoTraceCard);

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TAG)) {
  window.customCards.push({
    type: CARD_TAG,
    name: "裹迹 · GuoTrace",
    description: "多账号包裹状态、商品图片和物流时间线卡片",
    preview: true,
  });
}

console.info(`%c G U O T R A C E %c v${CARD_VERSION} `, "color:white;background:#1689f5;font-weight:700", "color:#1689f5;background:transparent");
