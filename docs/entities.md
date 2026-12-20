# 让自动化读取每一件快递

> 本页适用于已停维的原 HA 集成「裹迹」。使用「裹迹 Docker」的用户请看 [Docker 版对应教程](../docker/README.md#接入说明)。

[返回首页](../README.md) · [账号与登录](troubleshooting.md#登录方式怎么选) · [通知蓝图](automation.md)

## 开启与核对

1. 打开「设置 → 设备与服务 → 裹迹」，找到需要的账号，点「配置 → 实体包裹明细」。每个账号独立选择。
2. 选「仅数量」「脱敏明细」或「完整明细」，保存后等账号重新加载。默认仅数量。
3. 打开该账号的设备，点「运输中」复制实体 ID。在「开发者工具 → 状态」找到它，展开 `parcels`。没有符合条件的包裹时列表为 `[]`。账号未成功加载时请先查「账号状态」。

**先确认谁能读实体。** 完整明细包含商品、真实运单号和待取码。轨迹可能有电话与地址。隐藏商品的卡片不能限制实体访问。裹迹要求 HA 记录器跳过 `parcels` 和 `untracked_orders`，自动化跟踪、第三方系统、模板结果仍可能留存。请勿公开分享。登录凭据和个人备注不写入明细。

管理员在裹迹手动标记已取后，对应运单从待取移到已完成，完整明细可通过 `manual_collection_at` 区分手动标记时间。原始轨迹不变。撤销后恢复平台状态。个人补录、别名不会写入实体。[取件工具说明](dashboard.md#取件工具)

## 一个可以试的模板

把下面的示例实体 ID 换成实际账号的「运输中」实体，在「开发者工具 → 模板」试运行。模板只读本地同步结果，不发起平台查询。

```jinja
{% set entity = 'sensor.example_in_transit' %}
{% if not has_value(entity) %}
  账号暂不可用
{% elif state_attr(entity, 'parcels') is none %}
  请先在账号配置中打开明细
{% else %}
  {% for p in state_attr(entity, 'parcels') %}
    {{ p.carrier or '快递' }} {{ p.masked_tracking_number }} · {{ p.latest_event | default(p.latest_time, true) }}
  {% else %}
    暂无可见的运输中包裹
  {% endfor %}
{% endif %}
```

## 状态与范围

| 实体 | `parcels` 内容 |
| --- | --- |
| 全部包裹 | 当前账号统计范围内的运单 |
| 进行中 | 待发货、运输中、派送中、待取件 |
| 待发货、运输中、派送中、待取件 | 各自对应一个状态 |
| 已完成 | 已签收、已取件 |
| 异常 | 异常、退回、已取消 |
| 未知状态 | 平台状态未能归类 |
| 最近更新 | 诊断实体，保留时间和同步摘要 |

- 实体数值仍是件数。`parcel_count` 是列出的件数，`hidden_count` 是隐藏件数，默认两者之和等于正常同步时的实体数值。隐藏或恢复会立即刷新明细。
- 如需让数量也跟着变，在该账号的「配置」里开启「数量传感器排除已隐藏包裹」。数量实体会标记 `exclude_hidden: true`，数值等于可见件数。仅数量模式也能开启，无需公开明细。最近更新实体上的 `scope_counts` 和 `scope_ready_for_pickup` 仍用于核对平台原始分组。
- 「全部包裹」还列出无单号订单 `untracked_orders` 和笔数 `untracked_count`。「待发货」仅列出其中待发货的订单。它们不计入运单数，已匹配到运单的订单不重复列出。
- 按账号分别计算。菜鸟和淘宝默认只含本账号，可[开启关联号码](dashboard.md#账号筛选与包裹归属)。卡片的天数、搜索和分页不改变实体。轨迹以最近同步实际取得的内容为准，缺失时留空。`partial` 表示不完整，`stale` 表示沿用旧数据。
- 只想听到站通知可用[现成蓝图](automation.md)，无需开放完整明细。

## 字段约定

`parcel_attributes` 取值为 `counts`、`masked` 或 `full`。后两档使用 `parcel_schema: 1`。每一项均为对象。

| 范围 | 字段 |
| --- | --- |
| 脱敏和完整 | `parcel_id`、`source`、`account_scope`、`carrier`、`masked_tracking_number`、`canonical_status`、`latest_time`、`order_time`、`signed_time` |
| 完整 | `account_id`、`account_name`、`tracking_number`、`title`、`image_url`、`carrier_code`、`raw_status`、`latest_event`、`latest_location`、`estimated_delivery`、`pickup_station`、`pickup_code`、`first_seen_at`、`last_seen_at`、`timeline_source`、`timeline` |
| 轨迹每一项 | `time`、`text`、`location`、`status_code` |
| 无单号订单 | `kind`、`source`、`date`、`account_scope`。完整档增加 `title`、`image_url`、`status` |

完整档还可能包含出发城市 `origin_city`、目的城市 `destination_city`、已扫描城市 `route_cities`、预计途经城市 `predicted_cities` 和下一站预报 `next_station_eta`。这些可选字段取决于平台返回内容。

取件码只在待取且平台允许展示时返回。商品图地址去除查询参数，部分需要签名的图片可能无法直接显示。
