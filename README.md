<div align="center">
  <img src="assets/guotrace-logo-master.png" width="132" alt="裹迹 GuoTrace">
  <h1>裹迹 · GuoTrace</h1>
  <p>把家里不同平台、不同账号的快递，放在同一张 Home Assistant 卡片上。</p>
  <p>
    <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&amp;repository=homeassistant-guotrace&amp;category=integration"><img src="assets/add-hacs.svg" alt="一键添加到 HACS" width="200" height="46"></a>
    <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace"><img src="assets/add-guotrace.svg" alt="一键添加裹迹集成" width="200" height="46"></a>
  </p>
  <p>先在 HACS 确认添加并下载 → 重启 Home Assistant → 再点「一键添加裹迹集成」登录。</p>
  <p><a href="#安装">安装</a> · <a href="#添加账号">添加账号</a> · <a href="#概览页单列卡片">概览页单列卡片</a> · <a href="#侧边栏没有裹迹">找回侧边栏入口</a> · <a href="#手动添加卡片">手动添加卡片</a> · <a href="#卡片设置">卡片设置</a> · <a href="#来源与支持">来源与支持</a></p>
</div>

出门前看一眼「待取」，就知道有没有包裹要带回来。想知道某件快递到了哪里，点开商品下方的物流轨迹就能看。客厅大屏和手机可以各放一张卡片，共用账号，分别设置显示内容。

![裹迹深色仪表盘，商品图、名称和物流信息已打码](assets/dashboard-redacted.png)

> 深色预览基于实际使用截图，已用 AI 遮盖商品图、商品名和个人信息，部分界面细节可能与实际显示有差异。下方浅色预览使用虚构数据。

<details>
<summary>查看浅色主题与双列布局</summary>

![使用虚构账号的浅色主题双列卡片](assets/preview.png)

</details>

## 能做什么

- **多平台、多账号**　每次添加集成时选择平台和账号昵称。同一平台可以添加多个账号，也可以在卡片上单独查看一个账号。
- **按运单合并**　多个账号里的同一运单在总览中只显示一次。未提供运单号的京东订单单独列出，不计入包裹数量。
- **包裹详情**　按平台实际返回展示商品图、承运商、物流轨迹、取件信息与签收时间。缺少图片时显示纸箱。卡片顶部显示同步时间。
- **自动化**　每个账号提供总数、进行中、运输中、派送中、待取、已完成、异常和未知数量，以及最近同步时间。可以用「待取」传感器从 0 变成正数触发提醒。

## 安装

**已经安装 HACS**　点击[一键添加到 HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&repository=homeassistant-guotrace&category=integration)，在自己的 HA 中确认添加仓库并下载「裹迹」。重启 Home Assistant 后，点击[一键添加裹迹集成](https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace)，选平台并登录。已下载并重启的用户可直接点第二个按钮。

首次使用 My Home Assistant 时，按提示填写平时打开 HA 的地址。跳转失败时可以按下方步骤操作。没有安装 HACS 也可以[手动安装](#手动安装)。

在 Home Assistant 默认的仪表盘存储模式下，添加集成并成功加载后，侧边栏会自动出现 **裹迹**。打开就能看到「包裹」页和「我家的包裹」卡片。前端卡片随集成一起安装，通常无需单独下载或手写 YAML。

已经添加了集成？可以直接查看[侧边栏没有裹迹](#侧边栏没有裹迹)或[卡片加载失败](#卡片加载失败)。

### 通过 HACS 自定义仓库

1. 打开 HACS，点击右上角 **⋮ → 自定义仓库**。
2. 填入 `https://github.com/bilezhou/homeassistant-guotrace`，类型选择 **集成**，点击 **添加**。
3. 搜索并下载「裹迹 · GuoTrace」，重启 Home Assistant，再继续[添加账号](#添加账号)。

### 手动安装

1. [下载 main 分支源码](https://github.com/bilezhou/homeassistant-guotrace/archive/refs/heads/main.zip)，解压后把 `custom_components/guotrace` 整个目录复制到 Home Assistant 配置目录下的 `custom_components/`。
2. 以 `/config` 为例，确认文件路径是 `/config/custom_components/guotrace/manifest.json`，避免多套一层文件夹。
3. 重启 Home Assistant，再继续[添加账号](#添加账号)。

> v0.7.8 在淘宝和菜鸟扫码窗口显示已收到的不同二维码数量，并拦截重复的换码结果。更新集成后请重启 Home Assistant，再强制刷新浏览器。已有账号无需重新扫码。

## 如何区分多个账号的包裹

在卡片右上角选择账号。**全部账号**按运单去重，同一运单只计一件。选中一个账号后，商品图、标题、快递公司、物流轨迹、取件码和状态统计都来自该账号。切换只读取 HA 已同步的数据，点刷新才会主动同步选中的账号。

如果卡片上有同一平台的多个账号，选中其中一个就能按运单比较。

- **本账号全部**默认显示该账号同步到的所有包裹，保留与其他账号重叠的运单。
- **仅此账号**显示本次只在这个账号查到的运单。
- **多个账号可见**显示同一运单也出现在本卡片内其他同平台账号的情况。

比较范围受卡片的账号配置和平台返回记录限制，不能据此判断谁下的单。不同账号的历史记录或同步时间可能不同。搜索和快递公司筛选会同步更新上面的数字。

## 添加账号

1. 打开 **设置 → 设备与服务 → 添加集成**，搜索「裹迹」或 `GuoTrace`。
2. 选择平台，填写方便辨认的账号昵称，按提示登录。添加同平台的第二个账号或其他平台时，重复这两步即可。
3. 点击左侧边栏的 **裹迹**，在「包裹」页右上角切换账号。默认选择「全部账号」。

| 平台 | 登录方式 | 数据范围与限制 |
| --- | --- | --- |
| 菜鸟 | 手机淘宝扫码或 Cookie | 包裹列表、商品图、取件信息、物流轨迹 |
| 淘宝订单 | 手机淘宝扫码或 Cookie | 使用菜鸟物流数据，可与同一运单的菜鸟记录合并 |
| 京东订单 | 官网登录后导入订单页请求或 Cookie | 实验功能。仅统计能读取运单号的记录，订单页可能只提供部分历史 |
| 拼多多 | 官网登录后导入订单页请求、Cookie 或访问令牌 | 完整会话可查询驿站和订单首屏，单独的令牌仅查询驿站 |
| 丰巢 | 手机号和短信验证码 | 柜机待取包裹及取件信息 |
| 小米快递 | 小米账号扫码或手动导入 | 建议填写已绑定的收件手机号，查件范围由小米服务决定 |

### 已经取走的包裹还显示待取

淘宝订单和菜鸟共用菜鸟物流数据。请先在卡片右上角选中对应账号，刷新后打开包裹详情，查看最新一条物流记录。

- 出现“您已取件”“驿站取件完成”等明确的取件记录时，裹迹会把包裹计入已完成，并隐藏旧取件码。
- 如果平台只返回“驿站代签收”或“已入柜”，仍会计入待取。包裹放了多少天不能证明已取走，调整卡片的已完成保留天数也不会改变待取数量。

若升级后仍有误判，反馈时请注明版本，以及最新一条属于“已取件”“驿站代签”还是其他状态。无需提供运单号、取件码或完整轨迹。

### 小米快递扫码或手动导入失败

先在官方应用确认当前小米账号能查看快递。添加其他平台时，无需删除已正常同步的账号。

- **扫码**　使用小米账号或米家 App 扫码，手机上确认授权给小米助手，再回到 HA 点「提交」。手机提示过期时，勾选「换一张二维码」并提交。如果授权失败后二维码已经消失，点一次「提交」获取新码。
- **手动导入**　只在本机核对同一次小米助手会话里是否同时有 `cUserId` 和服务令牌（`assistant_serviceToken` 或 `serviceToken`）。数字 `userId` 不能替代 `cUserId`。其他小米服务的登录信息不一定能用于快递查询。
- **提示 `xiaomi_session_rejected` 或 4001**　如果是在扫码确认后出现，说明裹迹已经尝试读取包裹列表，小米快递未接受这次查询。旧版的英文提示不能确定具体错误码。先在官方应用确认同一账号能看到快递，如有安全验证请按官方提示完成。若仍失败，无需反复换码。
- **仍然报错**　请在 Issues 中注明 HA 和裹迹版本、使用的登录方式、出错步骤及脱敏提示。请勿发送二维码、手机号、Cookie、令牌或完整日志。

### 京东或拼多多提示未识别到登录信息

先在电脑浏览器打开集成里的订单页，确认能看到自己的订单。按 F12 打开「网络」，刷新网页，选中订单页对应的「文档」请求，从「请求标头」复制 Cookie 的值。只在自己可信的 HA 配置窗口中粘贴，不要在终端执行。也支持复制为 cURL，若复制结果不含登录信息，改用上面的方式。

| 提示 | 如何处理 |
| --- | --- |
| 没有读到登录信息 | 确认选中了订单页面的请求，避开静态图片、登录跳转和响应标头里的 Set-Cookie。 |
| 请求地址与当前平台不匹配 | 回到当前所选平台的官方 HTTPS 订单页重新复制。 |
| 京东登录信息不完整 | 在本机检查电脑版是否同时有 `thor` 和 `pin`，手机版是否同时有 `pt_key` 和 `pt_pin`。 |
| 拼多多登录信息不完整 | 在本机检查订单页 Cookie 是否有 `PDDAccessToken`。 |

这些提示发生在本地解析阶段。成功解析后，裹迹还会向平台验证登录。反馈问题时，只需提供平台、版本、复制方式和提示文字。不要发送 Cookie、请求原文或登录二维码。

### 菜鸟或淘宝扫码时提示失效

裹迹显示二维码前会检查一次扫码状态。如果淘宝已明确返回过期，裹迹会重新取码一次。平台要求验证或限流时会停止。

同一个添加窗口会显示已出现过多少张不同的二维码。勾选「换一张二维码」并提交后，如果数字从 1 变为 2，说明 HA 收到了不同的扫码内容。若平台返回相同内容，裹迹会隐藏重复码并给出提示。切换到新窗口后，计数重新开始。

扫码确认时请关闭换码开关。若新码仍提示过期，反馈时请注明计数有没有变化、手机淘宝刚扫码时的提示类别，以及回 HA 提交后的提示类别。请勿发送二维码或扫码链接。

- **手机淘宝刚扫就提示失效**　关闭旧的添加窗口，重新打开后扫当前页面的二维码。若手动换过码，确认提交时请关闭「换一张二维码」。仍有问题时，请说明是手机提示失效还是 HA 提交后提示过期，勿附二维码。
- **HA 提示上一张二维码已过期**　下方显示的是新码，直接扫新码并在手机上确认。取消登录或无法读取扫码结果时，HA 会分别提示。

### 菜鸟或淘宝扫码确认后报错

如果手动导入的账号已经正常同步，保留这个账号即可，无需删除重加。看到 `qr_parcel_auth_failed` 说明扫码已确认，但菜鸟未接受本次包裹查询。仅凭这条提示无法确定具体原因。

1. 升级到最新版本并重启 HA，关闭旧的添加窗口。如果显示英文错误代码，尝试强制刷新网页或重新打开 HA 应用。
2. 在官方应用里确认当前账号能查看包裹。如有安全验证，请在官方应用完成。回到 HA 重新添加，使用手机淘宝扫码并确认。
3. 如果菜鸟未接受本次登录或包裹列表无法识别，按页面提示点击「提交」获取新码。也可以在显示二维码时勾选「换一张二维码」再提交。
4. 如果同一提示持续出现，请反馈 HA 版本、裹迹版本、选择的平台和提示文字。请勿发送 Cookie、二维码、运单或未脱敏日志。

<details>
<summary>登录提示与常见限制</summary>

- 菜鸟和淘宝使用手机淘宝扫码。小米使用米家或小米账号支持的扫一扫。手机确认后回到 Home Assistant 提交。
- 京东和拼多多使用网页登录导入。登录官网订单页，打开浏览器开发者工具的「网络」，刷新后复制订单页文档请求的 Cookie 或「复制为 cURL」文本。只粘贴到自己的 HA 配置窗口。集成按文本解析，不执行命令。
- 京东电脑版若需要动态渲染，Linux 主机需有可用的 `/usr/bin/python3` 和 `/usr/bin/chromium`。集成不会替你安装这些依赖。只有订单号而没有运单号时，卡片会显示单独的订单列表。
- 会话过期可按 HA 提示重新认证。扫码、短信、订单页和接口可用性受平台验证、账号权限及页面变化影响。不同平台的真实账号验证程度不同。

</details>

## 设置仪表盘

### 概览页单列卡片

裹迹自带独立卡片，无需再安装前端插件。在 **概览** 或其他可编辑的仪表盘上，点右上角铅笔 → **添加卡片**，搜索并选择 **裹迹 · GuoTrace**。它与侧边栏的「裹迹」共用账号，显示设置彼此独立。

想把包裹放在开关、天气等卡片旁边，可以在 **添加卡片 → 手动** 中粘贴下面的配置。待取和异常优先，已完成默认折叠。点状态切换列表，点商品查看详情和平台已提供的轨迹，点底部「查看全部」打开独立仪表盘。

<p align="center">
  <img src="assets/overview-card.png" alt="深色单列裹迹卡片，依次显示待取、派送中和运输中的示例包裹" width="540">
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
   /guotrace/guotrace-card.js?v=0.7.8
   ```

3. 保存后强制刷新页面，重新打开卡片。升级集成后，手动维护的地址请把 `v=` 后的版本号改为已安装的版本。

<details>
<summary>仅适用于已经用 YAML 管理资源的用户</summary>

如果已用 YAML 管理前端资源，将以下条目合并到现有的 `lovelace.resources` 列表，保留其他资源。保存后从仪表盘右上角菜单选择「重新加载资源」，再刷新页面。

```yaml
- url: /guotrace/guotrace-card.js?v=0.7.8
  type: module
```

</details>

相关操作可参考 Home Assistant 官方的[侧边栏设置](https://www.home-assistant.io/dashboards/customizing-the-sidebar/)、[仪表盘管理](https://www.home-assistant.io/dashboards/dashboards/)和[前端资源注册](https://contributors.home-assistant.io/frontend/custom-ui/resources/)。

## 卡片设置

**概览和完整页**　原来使用紧凑密度和单列列表的卡片会自动切换为概览。完整页可搜索商品、快递公司和已显示的运单号片段，按快递公司筛选，展开「账号状态」查看各账号最后成功时间。选择单个账号后，时间和手动同步只针对该账号。

**同步与数量**　点击刷新会请求平台更新。同一账号的手动刷新间隔为 60 秒。同步失败时会标记旧数据，数量大幅变化或分页异常时会给出提示。京东没有运单号的订单单独说明，不计入包裹数。拼多多订单页只取首屏，历史范围取决于平台。即使数量稳定，也不代表平台返回了全部历史订单。

**默认显示本次同步拿到的全部包裹。** 从卡片编辑器修改「已完成包裹保留天数」即可。集成每 15 分钟更新一次，保存的是当前快照。平台不再返回的历史包裹不会在本地永久归档。

| 设置 | 默认值 | 作用 |
| --- | --- | --- |
| `display_mode` | `auto` | `overview` 为概览，`full` 为完整页，自动模式下 `layout: list` 配合 `density: compact` 启用概览 |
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

## 隐私与问题反馈

请只添加本人有权访问的账号。登录凭据保存在 HA 配置条目中，请保护配置目录和备份。商品图片由浏览器从平台地址加载。能够访问集成数据的 HA 用户可能看到完整物流信息，卡片的隐藏开关仅影响显示。

[提交问题](https://github.com/bilezhou/homeassistant-guotrace/issues)时请说明 HA 版本、裹迹版本、平台、预期与实际结果。截图请遮挡昵称、订单和运单号、取件码、收件人、电话、位置及二维码。请勿上传 Cookie、令牌、登录请求或完整接口响应。

## 来源与支持

裹迹是基于 [O96u/ParcelHelper](https://github.com/O96u/ParcelHelper) 及其非官方 Android v0.2.0-alpha 移植版的**二次开发**。感谢原作者公开菜鸟会话、包裹列表和轨迹的实现。裹迹为 Home Assistant 重新实现了 Python 集成、多账号同步、传感器和 Lovelace 卡片。

感谢 [taobao-crawler](https://github.com/ZhuoerYu/taobao-crawler)、[ExpressAssistant](https://github.com/Halo0sama/ExpressAssistant) 和 [mijia-api](https://github.com/Do1e/mijia-api) 提供的登录流程与多平台实现参考。详见 [来源说明](NOTICE.md) 和 [GPL-3.0-only 许可证](LICENSE)。

如果裹迹对你有帮助，欢迎给[原项目](https://github.com/O96u/ParcelHelper)和[本仓库](https://github.com/bilezhou/homeassistant-guotrace)点一颗星。裹迹是独立社区项目，未获各平台官方背书。
