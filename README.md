<div align="center">
  <img src="assets/guotrace-logo-master.png" width="132" alt="裹迹 GuoTrace">
  <h1>裹迹 · GuoTrace</h1>
  <p>把家里不同平台、不同账号的快递，放在同一张 Home Assistant 卡片上。</p>
  <p><a href="#安装">安装</a> · <a href="#添加账号">添加账号</a> · <a href="#设置仪表盘">卡片设置</a> · <a href="#来源与支持">来源与支持</a></p>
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

### 通过 HACS 自定义仓库

1. 在 HACS 的「自定义仓库」里添加 `https://github.com/bilezhou/homeassistant-guotrace`，类型选择「集成」。
2. 搜索并下载「裹迹 · GuoTrace」，重启 Home Assistant。

### 手动安装

1. [下载 main 分支源码](https://github.com/bilezhou/homeassistant-guotrace/archive/refs/heads/main.zip)，解压后把 `custom_components/guotrace` 整个目录复制到 Home Assistant 配置目录下的 `custom_components/`。
2. 确认目录为 `/config/custom_components/guotrace/manifest.json` 或你实际配置目录中的对应路径，重启 Home Assistant。

前端卡片已随集成打包。v0.6.0 在 Home Assistant Core 2026.2.3 上做过部署测试。

## 添加账号

打开 **设置 → 设备与服务 → 添加集成**，搜索「裹迹」或 `GuoTrace`。选平台、取昵称、按提示登录。再添加一个账号时重复上述步骤。

| 平台 | 登录方式 | 数据范围与限制 |
| --- | --- | --- |
| 菜鸟 | 手机淘宝扫码或 Cookie | 包裹列表、商品图、取件信息、物流轨迹 |
| 淘宝订单 | 手机淘宝扫码或 Cookie | 使用菜鸟物流数据，可与同一运单的菜鸟记录合并 |
| 京东订单 | 官网登录后导入订单页请求或 Cookie | 实验功能。仅统计能读取运单号的记录，订单页可能只提供部分历史 |
| 拼多多 | 官网登录后导入订单页请求、Cookie 或访问令牌 | 完整会话可查询驿站和订单首屏，单独的令牌仅查询驿站 |
| 丰巢 | 手机号和短信验证码 | 柜机待取包裹及取件信息 |
| 小米快递 | 小米账号扫码或手动导入 | 建议填写已绑定的收件手机号，查件范围由小米服务决定 |

<details>
<summary>登录提示与常见限制</summary>

- 菜鸟和淘宝使用手机淘宝扫码。小米使用米家或小米账号支持的扫一扫。手机确认后回到 Home Assistant 提交。
- 京东和拼多多使用网页登录导入。登录官网订单页，打开浏览器开发者工具的「网络」，刷新后复制订单页文档请求的 Cookie 或「复制为 cURL」文本。只粘贴到自己的 HA 配置窗口。集成按文本解析，不执行命令。
- 京东电脑版若需要动态渲染，Linux 主机需有可用的 `/usr/bin/python3` 和 `/usr/bin/chromium`。集成不会替你安装这些依赖。只有订单号而没有运单号时，卡片会显示单独的订单列表。
- 会话过期可按 HA 提示重新认证。扫码、短信、订单页和接口可用性受平台验证、账号权限及页面变化影响。不同平台的真实账号验证程度不同。

</details>

## 设置仪表盘

存储模式下集成会尝试自动注册卡片，并创建侧边栏的「裹迹」仪表盘。如果需要添加到已有页面，请选「编辑仪表盘 → 添加卡片 → 裹迹」。如果提示找不到卡片，请在仪表盘资源中添加 JavaScript 模块 `/guotrace/guotrace-card.js?v=0.6.0`，然后刷新浏览器。

**默认显示本次同步拿到的全部包裹。** 从卡片编辑器修改「已完成包裹保留天数」即可。集成每 15 分钟更新一次，保存的是当前快照。平台不再返回的历史包裹不会在本地永久归档。

| 设置 | 默认值 | 作用 |
| --- | --- | --- |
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
