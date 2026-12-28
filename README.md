<div align="center">
  <img src="custom_components/guotrace/brand/icon.png" width="72" alt="裹迹">
  <h1>裹迹 · Home Assistant 原集成版（已停止维护）</h1>
</div>

> **本项目已停止维护 · 2026 年 12 月 28 日**
>
> 我决定停止维护裹迹的所有版本，包括 Docker 版、HAOS 应用、配套的 Home Assistant 连接器和原 HA 集成版。今后不再发布更新，也不再跟进问题反馈。
>
> 做裹迹的初衷，是让大家打开一个页面，就知道全家的快递到了哪里、还有几件没取。可只要有一个平台掉线，就可能漏掉包裹。我试过多种登录和续期方式，始终没能解决各平台登录凭证反复失效的问题。查个快递还要经常重新登录，离我最初想做的体验还有很大距离。
>
> 还有一个思路，留给愿意继续探索的朋友。可以在安卓模拟器里登录各平台的官方 App，再用本地脚本整理用户授权查看的快递信息。这个设想还没有经过长期验证，模拟器常驻也比较占内存，并不适合所有家庭设备。
>
> 很遗憾，以我目前的能力，只能陪裹迹走到这里了。源码、文档和历史版本会继续保留。欢迎有兴趣的开发者遵循项目许可，Fork 项目，继续开发和维护。感谢每一位试用裹迹、提出建议、帮忙排查问题的朋友。

[Docker 版源码和文档](https://github.com/bilezhou/guotrace-docker)　·　[历史版本迁移指南](https://github.com/bilezhou/guotrace-docker/blob/main/UPDATING.md)

## 版本对照

以下对照和教程供已有用户查阅。平台调整登录方式或接口后，现有版本的部分功能可能失效。

| 怎么选 | [Docker 版](https://github.com/bilezhou/guotrace-docker) | [原 HA 集成版](https://github.com/bilezhou/homeassistant-guotrace) |
| --- | --- | --- |
| 适合谁 | 有 NAS、Linux 主机或 HAOS，想全家用手机查件 | 已经在 HA 里使用原实体、卡片和提醒 |
| **优点** | 自带网页，HA Core 重启时仍可查件。支持补录取件码，按需接入地图和提醒 | 直接在 HA 里使用，不用另管容器。可沿用原自动化和每位 HA 用户的私人备注 |
| **限制** | 需要常开服务，网页登录会占用额外内存。共用管理访问码的人能看全部账号 | 同步依赖 HA 和运行环境。平台登录或接口变化后可能失效，已停止维护 |
| 账号与数据 | 在 Docker 管理账号。HA 用只读令牌，可只授权数量或包含包裹明细 | 在 HA 内添加账号，登录资料和配置由 HA 保存 |
| 安装与更新 | [主机定时更新](https://github.com/bilezhou/guotrace-docker/blob/main/UPDATING.md)或 HAOS 应用管理。[HACS 连接器](https://github.com/bilezhou/guotrace-docker#接入说明)单独更新 | 保留 [0.11.15 安装资料](https://github.com/bilezhou/homeassistant-guotrace/blob/main/docs/start.md)，不再发新版 |

两个版本都依赖平台授权，登录可能到期。取件码和轨迹以平台实际返回为准。

**已经在用 Docker？** [保留账号和数据卷迁移](https://github.com/bilezhou/guotrace-docker/blob/main/UPDATING.md#从旧仓库升级)。原 HAOS 应用请先[阅读迁移说明](https://github.com/bilezhou/guotrace-docker/blob/main/UPDATING.md#haos-应用)，不要直接卸载。本仓库的 Docker 分支和目录仅保留兼容入口，历史正式版见 [Docker 发布记录](https://github.com/bilezhou/guotrace-docker/releases)。

**想从原集成切换？** 请按[迁移清单](https://github.com/bilezhou/guotrace-docker#从原集成迁移)重新添加账号和调整自动化。两个版本可以并存，原实体不会自动替换。

## 原集成资料

<details>
<summary><b>原 HA 集成版</b>　展开 HACS 安装按钮、旧卡片和原版蓝图</summary>

仅用于原 HA 集成版。Docker 用户请使用[新仓库的只读连接器](https://github.com/bilezhou/guotrace-docker#接入说明)。

<p>
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&amp;repository=homeassistant-guotrace&amp;category=integration"><img src="assets/add-hacs.svg" width="160" alt="一键添加到 HACS"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace"><img src="assets/add-guotrace.svg" width="160" alt="一键添加裹迹集成"></a>
</p>

在 HA 2025.1.0 或更新版本中，先从 HACS 下载 GuoTrace，重启 HA，再添加「裹迹」。优先使用 Cookie，扫码仅供实验，丰巢使用短信验证。[安装图解](docs/start.md) · [登录与排查](docs/troubleshooting.md) · [恢复侧边栏](docs/dashboard.md#侧边栏没有裹迹)

原版卡片资源为 `/guotrace/guotrace-card.js?v=0.11.15`。[每人一张取件卡](docs/dashboard.md#每人一张取件卡) · [实体明细](docs/entities.md) · [原版自动化教程](docs/automation.md)

[导入原版动态提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml) · [导入原版数量提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml)

</details>

[Docker 更新日志](https://github.com/bilezhou/guotrace-docker/blob/main/CHANGELOG.md) · [原集成更新日志](CHANGELOG.md) · [隐私与安全](SECURITY.md) · [开发文档](CONTRIBUTING.md)

基于 [O96u/ParcelHelper](https://github.com/O96u/ParcelHelper) 及其非官方 Android 移植版二次开发。[来源与致谢](NOTICE.md) · [GPL-3.0-only](LICENSE)

[☕ 请我喝杯咖啡](https://github.com/bilezhou/guotrace-docker#支持项目)
