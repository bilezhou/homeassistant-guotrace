<div align="center">
  <img src="custom_components/guotrace/brand/icon.png" width="76" alt="裹迹图标">
  <h1>裹迹 · GuoTrace</h1>
  <p>在 NAS 上独立查快递，或直接在 Home Assistant 里查看。</p>
  <p><a href="docker/README.md"><b>Docker 版安装教程</b></a>　·　<a href="docs/start.md"><b>HA 集成版安装教程</b></a>　·　<a href="CHANGELOG.md">更新日志</a></p>
</div>

## 版本对照

| | [Docker 版 0.2.0](docker/README.md) | [HA 集成版 0.11.15](docs/start.md) |
|---|---|---|
| 适合谁 | 有 NAS 或常开主机，想让家人用网页查看 | 已经有 HA，想在一处管理账号、卡片和提醒 |
| 安装成本 | 需要 Docker Compose，首次构建会安装 Chromium | 可用 HACS，不用另外维护容器 |
| 登录和资源 | 官网扫码按账号保存独立浏览器目录，打开网页登录时会占用额外内存 | 登录与平台读取运行在 HA 上，部分功能取决于 HA 的浏览器环境 |
| 自动化 | 可选只读连接器，每分钟读取缓存，支持传感器、侧边栏地图、取件码和两份专用提醒蓝图 | 有原版关注、事件和提醒蓝图，支持更细的个性化设置 |
| 使用限制 | 单管理员，持有访问码的人能看到全部账号。需用 Docker 版蓝图重建旧提醒 | **集成版已停止维护**，平台变化可能影响登录及数据读取 |

**想在 HA 里查看 Docker 数据？** 先[部署 Docker 版](docker/README.md#安装)，再按[连接器教程](docker/README.md#接入说明)填写地址和只读令牌。无需在两个版本重复登录。两种方式都可能因平台撤销授权而需要重新登录。

[设置 Docker 侧边栏地图与提醒蓝图](docker/automation.md) · [下载 Docker 版 ZIP](https://github.com/bilezhou/homeassistant-guotrace/archive/refs/heads/docker.zip) · [查看 Docker 源码](https://github.com/bilezhou/homeassistant-guotrace/tree/docker) · [Docker 更新日志](docker/CHANGELOG.md) · [阅读集成版文档](docs/start.md)

<img src="docker/dashboard-example.png" width="820" alt="Docker 版连接 HA 后的包裹地图和两件虚构包裹">

下文介绍原 **HA 集成版**。HACS 安装按钮和原版蓝图仅适用于该版本。

## 功能

**菜鸟、淘宝、京东、拼多多、丰巢、小米快递**均支持多账号。

| 场景 | 裹迹能做什么 |
| --- | --- |
| 取件 | 按驿站分组，点一下复制取件码。全家汇总时按运单去重 |
| [我的运单](docs/dashboard.md#我的运单) | 手动添加单号、补取件码、切换完整单号显示，按需复制或跳转查件 |
| 查件 | 看商品图和物流轨迹，给包裹改名、加备注或隐藏 |
| [包裹地图](docs/dashboard.md#包裹地图) | 一图看多平台物流，滚轮缩放、自动聚合、单件居中，支持[四套主题和自定义](docs/dashboard.md#卡片与地图主题) |
| 大屏 | 仅显示数量，隐藏商品和运单详情 |
| 提醒 | 关注单件或整个账号，支持小爱音箱、TTS、手机、邮件和夜间勿扰 |

<p align="center">
  <a href="assets/README.md"><img src="assets/summary-card.png" width="480" alt="仅数量卡片示例，待取 2 件、派送中 1 件、运输中 3 件"></a><br>
  <sub><a href="assets/README.md">查看手机概览、完整仪表盘和提醒示例</a></sub>
</p>

## 安装

从 **v0.11.0** 起，所有用户使用同一套集成、卡片和蓝图。已安装 0.9.x 或 0.10.x 的用户可直接[升级原集成](docs/start.md#升级裹迹)，无需重建账号。

需要 **Home Assistant 2025.1.0+**。使用 HACS 时按以下顺序操作。

<p>
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&amp;repository=homeassistant-guotrace&amp;category=integration"><img src="assets/add-hacs.svg" width="160" alt="一键添加到 HACS"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace"><img src="assets/add-guotrace.svg" width="160" alt="一键添加裹迹集成"></a>
</p>

1. 点「一键添加到 HACS」，搜索并下载 **GuoTrace**，然后**重启 Home Assistant**。
2. 点「一键添加裹迹集成」，选平台，昵称可留空。点首屏的[快捷登录](docs/troubleshooting.md#登录方式怎么选)查看官网与复制步骤。**优先用 Cookie 登录，扫码仅供实验**。丰巢用短信验证。
3. 登录成功后，在默认仪表盘存储模式下，侧边栏会自动出现 **裹迹**。每个账号单独添加一次。

[安装图解](docs/start.md) · [手动安装](docs/start.md#手动安装) · [登录方法](docs/troubleshooting.md#登录方式怎么选) · [升级](docs/start.md#升级裹迹)

## 使用

- **登录管理**　管理员可查近 7 天的登录记录，了解[京东独立浏览器与菜鸟续期](docs/troubleshooting.md#京东独立浏览器与菜鸟续期)，也可设置[京东备用登录](docs/troubleshooting.md#京东备用登录)或[香港站实验读取](docs/troubleshooting.md#京东香港站实验读取)。
- **查快递**　打开「裹迹」，点[取件清单](docs/dashboard.md#在哪里看取件码)按驿站看码，点包裹看轨迹或[添加备注](docs/dashboard.md#我的包裹备注)。
- **看地图**　在「包裹地图」点卡片切换路线，点「查看物流」打开详情。同城商品图可展开，放大到顶会自动分开。[查看演示和配色](docs/dashboard.md#包裹地图)
- **取件工具**　在完整页[补录取件码、给驿站起别名、查看取件统计](docs/dashboard.md#取件工具)。已取走但平台还没更新时，管理员可以在包裹详情里标记已取。
- **每人一张卡**　在仪表盘点「编辑 → 添加卡片 → 裹迹」，每张卡[只选一个账号](docs/dashboard.md#每人一张取件卡)，无需来回切换。
- **读取实体明细**　在账号的「配置」里开启[实体包裹明细](docs/entities.md)，用模板读取运输中、待取等各组包裹。
- **到站播报**　导入蓝图后创建自动化，选择账号、「新增待取件」和通知设备，保存并启用。[小爱音箱图解](docs/automation.md#有快递到驿站时让小爱提醒)

<a href="https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml"><img src="assets/add-blueprint.svg" width="200" alt="一键导入提醒蓝图"></a>

[星标关注](docs/automation.md#在卡片上关注快递) · [夜间勿扰](docs/automation.md#选择通知渠道和勿扰时段) · [导入数量蓝图](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml) · [卡片设置](docs/dashboard.md#卡片设置)

## 常见问题

<details>
<summary>侧边栏找不到裹迹，或卡片加载失败？</summary>

先确认「设置 → 设备与服务」中裹迹已加载，刷新页面或重开手机应用。仍有问题可[恢复侧边栏](docs/dashboard.md#侧边栏没有裹迹)或[检查卡片资源](docs/dashboard.md#卡片加载失败)。当前资源地址为 `/guotrace/guotrace-card.js?v=0.11.15`。

</details>

<details>
<summary>看不到包裹或取件码？</summary>

切到「全部账号」，清空筛选，查看「账号状态」。平台提供取件码时才会显示，公共屏幕的仅数量模式不显示取件码。

[菜鸟或淘宝传感器全为零](docs/troubleshooting.md#菜鸟或淘宝的数量传感器全为零) · [拼多多某个账号没有轨迹](docs/troubleshooting.md#拼多多某个账号没有轨迹)

</details>

<details>
<summary>多久同步一次？为什么还没收到提醒？</summary>

默认每 15 分钟同步一次，每个账号每分钟可[手动刷新](docs/dashboard.md#手动刷新快递)一次。首次同步记录当前状态，后续发现变化才通知。请确认已启用自动化，并检查[跟踪范围和勿扰设置](docs/automation.md#验证与排查)。

</details>

[更多问题](docs/troubleshooting.md) · [查看历史问题](https://github.com/bilezhou/homeassistant-guotrace/issues) · [隐私与安全](SECURITY.md) · [开发文档](CONTRIBUTING.md)

反复要求登录时，管理员可在「登录管理」查看[近 7 天登录记录](docs/troubleshooting.md#登录记录怎么看)，在「取件工具 → 同步记录」预览单个账号的反馈日志。请勿公开 Cookie、取件码、HA 原始日志或未打码的截图。

---

基于 [O96u/ParcelHelper](https://github.com/O96u/ParcelHelper) 及其非官方 Android 移植版二次开发。[来源与致谢](NOTICE.md) · [GPL-3.0-only](LICENSE)

<details>
<summary>☕ 请我喝杯咖啡</summary>

<p align="center">
  <img src="assets/coffee.jpg" width="200" alt="微信自愿支持裹迹"><br>
  <sub>如果裹迹帮你少跑了几趟驿站，欢迎请我喝杯咖啡。感谢支持！</sub>
</p>

</details>
