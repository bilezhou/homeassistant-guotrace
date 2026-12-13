<div align="center">
  <img src="assets/guotrace-logo-master.png" width="132" alt="裹迹 GuoTrace">
  <h1>裹迹 · GuoTrace</h1>
  <p>把家里不同平台、不同账号的快递，放在同一张 Home Assistant 卡片上。</p>
  <p>
    <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&amp;repository=homeassistant-guotrace&amp;category=integration"><img src="assets/add-hacs.svg" alt="一键添加到 HACS" width="200" height="46"></a>
    <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace"><img src="assets/add-guotrace.svg" alt="一键添加裹迹集成" width="200" height="46"></a>
    <a href="https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml"><img src="assets/add-blueprint.svg" alt="一键导入提醒蓝图" width="200" height="46"></a>
  </p>
  <p>① HACS 下载后重启 HA　→　② 添加集成并登录　→　③ 按需导入蓝图，创建自动化</p>
  <p><a href="docs/start.md"><b>新手图解</b></a> · <a href="docs/automation.md"><b>蓝图与小爱播报图解</b></a> · <a href="#添加账号">六个平台</a> · <a href="docs/dashboard.md">卡片设置</a> · <a href="docs/troubleshooting.md">常见问题</a> · <a href="CHANGELOG.md">更新日志</a></p>
</div>

**v0.8.20** · Home Assistant 2025.1.0 起 · HACS 自定义仓库 · [GPL-3.0-only](LICENSE)

> [!IMPORTANT]
> **优先使用 Cookie 登录，扫码仅为实验功能。** 菜鸟、淘宝、京东、拼多多和小米快递默认进入 Cookie 导入页。丰巢使用短信登录。扫码可能反复提示过期，遇到问题请直接切回 Cookie。登录信息只填在自己的可信 HA 中。[查看各平台登录步骤](docs/troubleshooting.md#登录方式怎么选)

## 点星标跟踪快递

在「裹迹」点 **☆** 关注单件，或打开 **关注设置** 为一个账号自动关注全部快递。点「只看已关注」可筛出重点包裹。在新版蓝图里为这个账号选 **只提醒已关注 → 每次物流更新**，保存并启用一次。以后调整星标无需再改自动化。

<img src="assets/guides/follow-card.png" width="545" alt="裹迹卡片示例，点星标关注一件礼物，另一个包裹保持未关注">

[关注与取消图解](docs/automation.md#在卡片上关注快递) · [同时发手机、邮件、TTS 和设置夜间勿扰](docs/automation.md#选择通知渠道和勿扰时段) · [用备注替换商品名](docs/dashboard.md#我的包裹备注)

已经装过旧蓝图？更新集成并重启后，在 HA 蓝图列表里选对应蓝图右侧 **⋮ → 重新导入蓝图**，再编辑已有自动化。手动安装的用户请更新原路径的 YAML。旧的「账号全部或手填标识」模式不受星标控制。

## 快递到驿站，让小爱提醒

> “2 件快递到驿站了，请记得取件。”

1. 确认裹迹已同步，使用 **v0.8.17 或更新版本**。[一键导入包裹动态提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml)，预览后确认导入。
2. 打开 [HA 蓝图列表](https://my.home-assistant.io/redirect/blueprints/)，点 **裹迹 · 包裹动态提醒** 创建自动化。选一个账号，跟踪标识留空，提醒时机选 **新增待取件**。
3. 选择支持 Xiaomi Miot Auto 的音箱，保存并启用。没有音箱也能用，默认发 HA 通知。只关心某几件时，去包裹详情复制标识，改选 **每次物流更新**。

**[看图填写每一项](docs/automation.md#有快递到驿站时让小爱提醒)** · [只跟踪一件或多件](docs/automation.md#跟踪指定包裹的物流更新) · [手机推送与通用 TTS](docs/automation.md#其他通知方式) · [旧版按数量提醒](docs/automation.md#按待取数量提醒)

裹迹默认每 15 分钟同步一次。首次同步只记下当前状态，后续发现新进度才提醒。**导入蓝图后还要创建并保存自动化**，安装集成不会自动开启播报。

<details>
<summary>展开看图 · 从导入到第一次播报</summary>

<img src="assets/guides/import.png" width="570" alt="设置、自动化与场景、蓝图，预览后导入并点击名称创建自动化">
<img src="assets/guides/pickup.png" width="570" alt="选择账号，标识留空，选择新增待取件和小爱音箱，保存">

以上为操作示意图。遇到问题可按[验证与排查步骤](docs/automation.md#验证与排查)逐项检查。

</details>

## 选择适合你的用法

同一运单在「全部账号」只算一件，选中菜鸟或淘宝账号后，默认只看本账号，绑定号码的包裹和归属待确认的包裹可[分开查看](docs/dashboard.md#账号筛选与包裹归属)。

<p align="center"><img src="assets/summary-card.png" alt="仅数量卡片示例，待取两件、派送一件、运输三件" width="540"></p>

| 想怎么用 | 从这里开始 |
| --- | --- |
| 客厅屏幕只看数量 | [仅数量模式](docs/dashboard.md#仅数量模式)只请求汇总，不显示商品、运单或取件码 |
| 马上查一下物流 | [手动刷新快递](#手动刷新快递)，可更新当前账号或全部账号 |
| 手机首页看在途包裹 | [概览卡片](docs/dashboard.md#概览页单列卡片)默认只看待处理，待发货订单可展开，点商品查看详情 |
| 首页卡片固定大小 | 在编辑器设置[整卡固定高度](docs/dashboard.md#整卡固定高度)，例如 480 像素。展开订单时下方卡片保持原位 |
| 查找某个包裹 | [完整仪表盘](docs/dashboard.md#卡片设置)支持搜索、快递公司筛选、查看轨迹和签收时间 |
| 记下哪件礼物先别拆 | 在包裹详情里[添加个人备注或替换名称](docs/dashboard.md#我的包裹备注)，也能按原名和备注搜索 |
| 待取数量增加时收到通知 | [导入数量提醒蓝图](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml) · [填写说明](docs/automation.md#按待取数量提醒)，适合旧版或只关注总数的家庭 |

<details>
<summary>展开查看手机概览、完整仪表盘和浅色主题</summary>

<img src="assets/overview-card.png" width="480" alt="使用虚构数据的单列概览">

![裹迹深色仪表盘，商品图、名称和物流信息已打码](assets/dashboard-redacted.png)

> 深色预览基于实际使用截图，已用 AI 遮盖商品图、商品名和个人信息，部分界面细节可能与实际显示有差异。下方浅色预览使用虚构数据。

![使用虚构账号的浅色主题双列卡片](assets/preview.png)

</details>

## 安装

第一次使用可跟着[安装与首次同步图解](docs/start.md)操作。已有账号、只想添加通知的用户可直接去[蓝图教程](docs/automation.md)。

**已经安装 HACS**　点击[一键添加到 HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&repository=homeassistant-guotrace&category=integration)，在自己的 HA 中确认添加仓库并下载「裹迹」。重启 Home Assistant 后，点击[一键添加裹迹集成](https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace)，选平台并登录。已下载并重启的用户可直接点第二个按钮。

首次使用 My Home Assistant 时，按提示填写平时打开 HA 的地址。跳转失败时可以按下方步骤操作。没有安装 HACS 也可以[手动安装](#手动安装)。

在 Home Assistant 默认的仪表盘存储模式下，添加集成并成功加载后，侧边栏会自动出现 **裹迹**。打开就能看到「包裹」页和「我家的包裹」卡片。前端卡片随集成一起安装，通常无需单独下载或手写 YAML。

已经添加了集成？可以直接查看[侧边栏没有裹迹](docs/dashboard.md#侧边栏没有裹迹)或[卡片加载失败](docs/dashboard.md#卡片加载失败)。

### 通过 HACS 自定义仓库

1. 打开 HACS，点击右上角 **⋮ → 自定义仓库**。
2. 填入 `https://github.com/bilezhou/homeassistant-guotrace`，类型选择 **集成**，点击 **添加**。
3. 搜索并下载「裹迹 · GuoTrace」，重启 Home Assistant，再继续[添加账号](#添加账号)。

### 手动安装

1. [下载 main 分支源码](https://github.com/bilezhou/homeassistant-guotrace/archive/refs/heads/main.zip)，解压后把 `custom_components/guotrace` 整个目录复制到 Home Assistant 配置目录下的 `custom_components/`。
2. 以 `/config` 为例，确认文件路径是 `/config/custom_components/guotrace/manifest.json`，避免多套一层文件夹。
3. 重启 Home Assistant，再继续[添加账号](#添加账号)。

**补查物流**　各账号都没有轨迹时，可选用[快递100或快递鸟](docs/dashboard.md#第三方物流查询)。第三方服务默认关闭，需自备接口凭据。

**从旧版升级**　备份配置，更新集成，重启 HA 后刷新浏览器。无需删除已有账号。若卡片仍是旧版，请按[资源检查步骤](docs/dashboard.md#卡片加载失败)核对 `/guotrace/guotrace-card.js?v=0.8.20`。回退前可将 `summary` 卡片改回 `overview`。

## 添加账号

1. 打开 **设置 → 设备与服务 → 添加集成**，搜索「裹迹」或 `GuoTrace`。
2. 选择平台，填写昵称，提交后直接粘贴 Cookie。每个账号单独添加。丰巢按提示完成短信验证。
3. 如需其他方式，留空 Cookie，打开页面下方的「尝试扫码登录（实验功能）」或「官网登录并快捷导入」后提交。选项随平台变化，默认关闭。
4. 点击左侧边栏的 **裹迹**，在「包裹」页右上角切换账号。默认选择「全部账号」。

重新认证也优先使用 Cookie。扫码失败时，勾选「改用 Cookie 登录」并提交即可返回，原账号无需删除。请用原账号重新登录。

| 平台 | 登录方式 | 数据范围与限制 |
| --- | --- | --- |
| 菜鸟 | Cookie 优先，手机淘宝扫码仅供实验 | 包裹列表、商品图、取件信息、物流轨迹及平台返回的待发货订单 |
| 淘宝订单 | Cookie 优先，手机淘宝扫码仅供实验 | 使用菜鸟物流数据，无运单的待发货订单单独显示，生成运单后按订单关联去重 |
| 京东订单 | 订单页 Cookie 优先，也可快捷导入 | 正常同步时可保存京东下发的[会话更新](docs/troubleshooting.md#京东登录会自动续期吗)。电脑版支持动态加载。无运单号的订单单列，暂时加载失败时标记旧数据，最多保留一小时 |
| 拼多多 | 完整 Cookie 优先，也可快捷导入或使用访问令牌 | 完整会话可查询驿站和近期订单，在[支持的环境](docs/troubleshooting.md#拼多多历史订单与京东动态加载)下自动翻页读取官网可见历史。无运单号订单单列。单独的令牌仅查询驿站。可以[指定菜鸟账号补查物流](docs/dashboard.md#拼多多用菜鸟补查物流) |
| 丰巢 | 手机号和短信验证码 | 柜机待取包裹及取件信息 |
| 小米快递 | Cookie 优先，小米账号扫码仅供实验 | 建议填写已绑定的收件手机号，查件范围由小米服务决定 |

平台返回的包裹范围、图片和物流详情可能不同。裹迹每 15 分钟自动同步，每个账号每分钟可手动同步一次。默认展示平台本次返回的所有包裹，每张卡片都可设置已结束订单和包裹的保留天数。已退款、换货或补寄成功等订单也按此设置过滤。[如何区分多个账号的包裹](docs/dashboard.md#如何区分多个账号的包裹) · [扫码与同步排查](docs/troubleshooting.md)

## 查看物流与清理包裹

**我的备注**　打开有运单号的包裹，点「添加备注」，输入「周末带给爸妈」。可以在名称下方补充一行，或用备注替换名称。显示方式随备注保存，同一 HA 用户在不同设备上都能看到。关闭 `show_notes` 会显示平台原名，共用屏幕建议用仅数量模式。

点击快递下方的 **查看完整物流轨迹** 或 **查看物流信息**，在弹窗里查看时间线。只有一条或没有轨迹时，裹迹会尝试从该账号补查，平台只提供订单状态时会说明原因。

**不方便显示的快递**可以在详情弹窗点「隐藏此包裹」。管理员也可以在完整仪表盘点「管理包裹」批量选择，或点「清理异常」只处理异常件。隐藏的运单可以从「已隐藏」恢复。[了解作用范围与平台限制](docs/dashboard.md#物流弹窗与隐藏包裹)

## 手动刷新快递

右上角选中一个账号后，点 **刷新当前账号** 只更新该账号，点 **刷新全部账号** 可一次更新这张卡片里的所有账号，更新后保留当前选择和搜索条件。默认「全部账号」视图直接显示 **刷新全部账号**。每个账号独立计时，60 秒内重复点击会提示还要等多久。[查看刷新说明](docs/dashboard.md#手动刷新快递)

## 设置仪表盘

**手机滚动和历史订单**　概览默认隐藏已完成和已结束的售后订单。完整页按本卡片的保留天数查看历史。手机默认随页面滚动，长列表可以分批展开。状态栏数字、账号提醒、无运单号订单和底部入口均可在[卡片设置](docs/dashboard.md#卡片设置)中调整。

在仪表盘点 **编辑 → 添加卡片 → 手动**，粘贴下面两行即可在公共屏幕展示件数。

```yaml
type: custom:guotrace-card
display_mode: summary
```

[概览页单列卡片](docs/dashboard.md#概览页单列卡片) · [侧边栏没有裹迹](docs/dashboard.md#侧边栏没有裹迹) · [手动添加卡片](docs/dashboard.md#手动添加卡片) · [卡片设置与完整示例](docs/dashboard.md#卡片设置)

## 隐私与问题反馈

凭据保存在自己的 HA 配置中，请保护配置目录和备份。仅数量模式限制这张卡片请求的数据，其他仪表盘和 HA 接口仍受原有账号权限控制。详情模式下浏览器可能从平台加载商品图。

遇到问题请先看[常见问题](docs/troubleshooting.md)，再[提交已脱敏的反馈](https://github.com/bilezhou/homeassistant-guotrace/issues/new/choose)。请勿公开 Cookie、令牌、登录请求、原始日志和包含个人信息的截图。另见[安全反馈](SECURITY.md)和[参与开发](CONTRIBUTING.md)。

## 来源与支持

裹迹是基于 [O96u/ParcelHelper](https://github.com/O96u/ParcelHelper) 及其非官方 Android v0.2.0-alpha 移植版的**二次开发**。感谢原作者公开菜鸟会话、包裹列表和轨迹的实现。裹迹为 Home Assistant 重新实现了 Python 集成、多账号同步、传感器和 Lovelace 卡片。

感谢 [taobao-crawler](https://github.com/ZhuoerYu/taobao-crawler)、[ExpressAssistant](https://github.com/Halo0sama/ExpressAssistant) 和 [mijia-api](https://github.com/Do1e/mijia-api) 提供的登录流程与多平台实现参考。详见 [来源说明](NOTICE.md) 和 [GPL-3.0-only 许可证](LICENSE)。

如果裹迹对你有帮助，欢迎给[原项目](https://github.com/O96u/ParcelHelper)和[本仓库](https://github.com/bilezhou/homeassistant-guotrace)点一颗星。裹迹是独立社区项目，未获各平台官方背书。

## ☕ 请我喝杯咖啡

如果裹迹让你少翻了几个 App、少跑了几趟驿站，欢迎请我喝杯咖啡。感谢你支持裹迹的开发和维护！

<p align="center">
  <img src="assets/coffee.jpg" width="220" alt="微信扫码，自愿支持裹迹的开发与维护"><br>
  <sub>微信扫一扫 · 自愿支持，不影响任何功能的使用</sub>
</p>
