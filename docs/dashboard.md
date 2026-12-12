# 仪表盘与卡片

[返回首页](../README.md) · [账号与同步排查](troubleshooting.md) · [取件提醒](automation.md)

## 仅数量模式

在卡片编辑器的「卡片模式」选择「仅数量」，或手动添加以下配置。

```yaml
type: custom:guotrace-card
title: 我家的包裹
display_mode: summary
```

<img src="../assets/summary-card.png" alt="使用虚构件数的仅数量卡片" width="540">

- 卡片请求所选账号的汇总。服务端先按运单去重，再计算待取、派送中、运输中和异常。标题区显示总数和已完成，有待发货或未知状态时会在底部补充。
- 可以通过编辑器选择账号范围（`entry_ids`）。列表筛选、显示天数和条数上限仅作用于详情列表。如果共享屏幕，建议保留通用标题，避免在自定义标题里写姓名。
- 此模式的包裹查询不会返回商品、账号昵称、运单或轨迹。请留意其他卡片、通知和 HA 账号权限。某个账号同步失败时，汇总可能包含上次结果。
- 后端和卡片都需要 v0.8.0 或更新版本。读取失败时不会自动切换到明细查询。

## 手动刷新快递

- 查看「全部账号」时，点 **刷新全部账号** 即可。选中一个账号后，会同时显示 **刷新当前账号** 和 **刷新全部账号**。仅数量模式只提供全部刷新。
- 「全部」指这张卡片允许的账号。没有设置 `entry_ids` 时，默认包含所有已加载账号。选中某个账号时刷新全部，列表会留在该账号，搜索和筛选条件会保留。
- 每个账号每 60 秒最多手动同步一次。例如刚刷新了甲，马上刷新全部，乙仍能更新，甲显示剩余等待时间。提示会列出成功、需核对、失败或等待的数量。失败时请检查账号状态，保留的上次结果可能已经过时。
- 看不到按钮时，确认卡片和集成均已更新，在卡片设置中开启标题栏和刷新按钮（`show_header: true`、`show_refresh: true`）。

## 如何区分多个账号的包裹

在卡片右上角选择账号。**全部账号**按运单去重，同一运单只计一件。选中一个账号后，商品图、标题、快递公司、物流轨迹、取件码和状态统计都来自该账号。切换只读取 HA 已同步的数据。需要主动同步时，选择对应的刷新范围。

如果卡片上有同一平台的多个账号，选中其中一个就能按运单比较。

- **本账号全部**默认显示该账号同步到的所有包裹，保留与其他账号重叠的运单。
- **仅此账号**显示本次只在这个账号查到的运单。
- **多个账号可见**显示同一运单也出现在本卡片内其他同平台账号的情况。

比较范围受卡片的账号配置和平台返回记录限制，不能据此判断谁下的单。不同账号的历史记录或同步时间可能不同。搜索和快递公司筛选会同步更新上面的数字。

## 设置仪表盘

### 概览页单列卡片

裹迹自带独立卡片，无需再安装前端插件。在 **概览** 或其他可编辑的仪表盘上，点右上角铅笔 → **添加卡片**，搜索并选择 **裹迹 · GuoTrace**。它与侧边栏的「裹迹」共用账号，显示设置彼此独立。

想把包裹放在开关、天气等卡片旁边，可以在 **添加卡片 → 手动** 中粘贴下面的配置。待取和异常优先，已完成默认折叠。点状态切换列表，点商品查看详情和平台已提供的轨迹，点底部「查看全部」打开独立仪表盘。

<p align="center">
  <img src="../assets/overview-card.png" alt="深色单列裹迹卡片，依次显示待取、派送中和运输中的示例包裹" width="540">
</p>

*单列预览使用虚构账号与包裹数据。*

```yaml
type: custom:guotrace-card
title: 我的快递
display_mode: overview
layout: list
density: compact
group_by: none
show_group_heading: false
sort_by: status
card_height: 360
card_padding: 8
font_scale: 0.9
status_filter_style: wrap
image_size: 68
title_lines: 1
event_lines: 1
show_account: false
show_pickup: false
show_tracking: false
show_location: false
show_timeline: false
show_untracked_orders: false
```

`card_height` 限制包裹列表的最大高度，单位为像素，标题和筛选栏另计。设为 `0` 可以随内容展开。想在卡片里展开物流轨迹，把 `show_timeline` 改成 `true`。共用屏幕上可将 `show_images` 和 `show_event` 设为 `false`，隐藏商品图和物流正文。

### 侧边栏没有裹迹

先到 **设置 → 设备与服务** 确认裹迹已加载，再强制刷新浏览器（Windows 下按 `Ctrl + F5`）或重新打开手机应用。也可以保留自己的 HA 地址和端口，把网址路径换成 `/guotrace-packages/packages`，直接打开默认的「包裹」页。

| 看到的情况 | 怎么处理 |
| --- | --- |
| 页面能打开，侧边栏没有入口 | 长按侧边栏顶部的 **Home Assistant**，在「编辑侧边栏」里恢复显示「裹迹」。也可以从 **个人资料 → 外观** 编辑侧边栏。 |
| 「设置 → 仪表盘」里已有「裹迹」，但大家都看不到 | 请管理员点击该行的 **⋮ → 编辑**，开启「在侧边栏显示」并保存。检查仪表盘是否限制为仅管理员可见。 |
| 仪表盘列表里没有「裹迹」 | 按下方步骤新建仪表盘，或直接把卡片添加到已有的仪表盘。 |
| 已经看到卡片，包裹列表却是空的 | 切回「全部账号」和「全部」，查看该账号的登录状态和最近同步时间。无需重新创建仪表盘。 |

### 手动添加卡片

如果想把包裹放到现有的可编辑仪表盘，直接从第 2 步开始。

1. 用管理员账号打开 **设置 → 仪表盘 → 添加仪表盘**，新建空白仪表盘。标题填「裹迹」，网址路径可填 `guotrace-manual`，勾选「在侧边栏显示」，点击 **创建**。
2. 打开目标仪表盘，点右上角铅笔进入编辑，选择 **添加卡片**。分区布局请点目标分区内的 **＋**。
3. 搜索「裹迹」或 `GuoTrace`，选中卡片，点击 **保存 → 完成**。也可以在卡片选择器里选 **手动**，粘贴以下两行并保存。

```yaml
type: custom:guotrace-card
title: 我家的包裹
```

### 卡片加载失败

如果搜不到卡片，或手动添加后提示 `Custom element doesn't exist: guotrace-card`，先确认已添加并加载集成，再检查卡片资源。

1. 用管理员账号在 **个人资料** 中开启 **高级模式**，进入 **设置 → 仪表盘 → 右上角 ⋮ → 资源**。
2. 查找 `/guotrace/guotrace-card.js`。如果缺少，点击 **添加资源**，类型选择 **JavaScript 模块**，网址填入下方地址。如果同一路径已有旧版本，编辑原记录即可，避免重复加载。

   ```text
   /guotrace/guotrace-card.js?v=0.8.0
   ```

3. 保存后强制刷新页面，重新打开卡片。升级集成后，手动维护的地址请把 `v=` 后的版本号改为已安装的版本。

<details>
<summary>仅适用于已经用 YAML 管理资源的用户</summary>

如果已用 YAML 管理前端资源，将以下条目合并到现有的 `lovelace.resources` 列表，保留其他资源。保存后从仪表盘右上角菜单选择「重新加载资源」，再刷新页面。

```yaml
- url: /guotrace/guotrace-card.js?v=0.8.0
  type: module
```

</details>

相关操作可参考 Home Assistant 官方的[侧边栏设置](https://www.home-assistant.io/dashboards/customizing-the-sidebar/)、[仪表盘管理](https://www.home-assistant.io/dashboards/dashboards/)和[前端资源注册](https://contributors.home-assistant.io/frontend/custom-ui/resources/)。

## 卡片设置

**概览和完整页**　原来使用紧凑密度和单列列表的卡片会自动切换为概览。完整页可搜索商品、快递公司和已显示的运单号片段，按快递公司筛选，展开「账号状态」查看各账号最后成功时间。选择单个账号后，时间指该账号的上次成功同步时间。

**同步与数量**　点击刷新会请求平台更新。同一账号的手动刷新间隔为 60 秒。同步失败时会标记旧数据，数量大幅变化或分页异常时会给出提示。京东没有运单号的订单单独说明，不计入包裹数。拼多多订单页只取首屏，历史范围取决于平台。即使数量稳定，也不代表平台返回了全部历史订单。

**默认显示本次同步拿到的全部包裹。** 从卡片编辑器修改「已完成包裹保留天数」即可。集成每 15 分钟更新一次，保存的是当前快照。平台不再返回的历史包裹不会在本地永久归档。

| 设置 | 默认值 | 作用 |
| --- | --- | --- |
| `display_mode` | `auto` | `summary` 仅数量，`overview` 为概览，`full` 为完整页，自动模式下 `layout: list` 配合 `density: compact` 启用概览 |
| `show_details` | `true` | 点击商品查看详情和轨迹。共享屏幕可关闭此项，同时关闭行内轨迹 `show_timeline` |
| `show_account` | `true` | 关闭后隐藏昵称，账号选择器改用平台和序号 |
| `completed_days` | `0` | 不限天数。填 `7` 只保留近 7 天的已完成包裹，进行中的包裹照常显示。完成时间不明的记录保留 |
| `max_items` | `0` | 不限数量。填正整数可限制当前账号与状态筛选下的显示件数 |
| `show_completed` | `true` | 关闭后隐藏已完成组 |
| `show_images` / `show_timeline` | `true` | 显示商品图和可展开的轨迹 |
| `show_tracking_number` | `false` | 默认遮挡部分运单号，关闭 `show_tracking` 可完全隐藏 |
| `group_by` | `status` | 可选 `status`、`account` 或 `none` |

每张卡片单独筛选，不改变其他卡片和传感器。账号传感器分别计数，总览合并重复运单，所以总览数字可能小于各账号之和。

### 示例一 · 全部包裹

```yaml
type: custom:guotrace-card
title: 我家的包裹
completed_days: 0
max_items: 0
layout: auto
columns: 0
status_filter_style: wrap
show_images: true
show_timeline: true
```

### 示例二 · 只看正在配送和待取的包裹

```yaml
type: custom:guotrace-card
title: 出门前看一眼
display_mode: overview
statuses:
  - ready_for_pickup
  - out_for_delivery
  - in_transit
layout: list
show_pickup: false
show_tracking: false
show_account: false
show_location: false
show_event: false
show_details: false
show_timeline: false
```

可视化编辑器还能调整账号、排序、列宽、卡片高度、图片位置和大小、文字行数、字体、颜色与圆角。鼠标停在卡片标题上可以查看当前版本。
