# 第一次使用裹迹 · HA 集成版

> HA 集成版已停止维护。使用 NAS 的读者可以先[对照两个版本](../README.md#版本对照)，或直接阅读 [Docker 独立部署与 HA 连接器教程](../docker/README.md)。

[返回首页](../README.md) · [手动安装](#手动安装) · [升级裹迹](#升级裹迹) · [登录与同步排查](troubleshooting.md)

跟着这页走一遍，你会在侧边栏看到包裹，还可以把快递卡片放到自己的首页。图中的账号和商品均为虚构示例。已有集成的用户可直接从[检查同步](#检查同步)开始。

## 安装并登录

<img src="../assets/guides/install.png" width="600" alt="安装顺序示意图，先在 HACS 下载，再重启 HA、添加集成、选择平台并登录">

1. 已安装 HACS 的用户点[添加裹迹仓库](https://my.home-assistant.io/redirect/hacs_repository/?owner=bilezhou&repository=homeassistant-guotrace&category=integration)，确认后在 HACS 搜索 `GuoTrace` 并**下载**。首次使用 My Home Assistant 时填写平时访问自己 HA 的地址。按钮打不开或没有安装 HACS 时，见[手动安装](#手动安装)。
2. 备份配置，在方便短暂停止自动化时重启 Home Assistant。服务恢复后点[添加裹迹集成](https://my.home-assistant.io/redirect/config_flow_start/?domain=guotrace)，也可以在 **设置 → 设备与服务 → 添加集成** 搜索「裹迹」。
3. 选择平台，昵称可留空。点「快捷登录」打开官网，按当前平台提示复制 Cookie，回到自己的可信 HA 粘贴并提交。丰巢直接用短信，扫码仅供实验。[按平台查看登录步骤](troubleshooting.md#登录方式怎么选)
4. 需要第二个账号时再次添加裹迹，使用另一个昵称，例如「家庭」。重新认证已有账号时保持原账号即可。

## 手动安装

以下两种方式任选一种。完成后从[安装并登录](#安装并登录)的第 2 步继续。

**有 HACS，按钮打不开**

1. 打开 HACS，点右上角 **⋮ → 自定义仓库**。
2. 填入 `https://github.com/bilezhou/homeassistant-guotrace`，类型选 **集成**，点 **添加**。
3. 搜索并下载 **裹迹 · GuoTrace**。

**没有 HACS**

1. [下载仓库 ZIP](https://github.com/bilezhou/homeassistant-guotrace/archive/refs/heads/main.zip) 并解压。
2. 把 `custom_components/guotrace` 整个文件夹复制到 HA 配置目录下的 `custom_components/`。
3. 确认路径类似 `/config/custom_components/guotrace/manifest.json`。卡片已随集成安装，提醒蓝图可按需[单独导入](automation.md#导入和创建自动化)。

## 升级裹迹

**从 0.9.x 或 0.10.x 升级**　沿用原有的 `custom_components/guotrace` 目录。只需更新一次，不用按版本号逐个安装。请保留 HA 的配置和存储目录，原有账号、实体 ID、备注、隐藏、关注、地图与卡片设置继续使用。

1. 查看[更新日志](../CHANGELOG.md)，备份 HA 配置。通过 HACS 更新，或用新版 `guotrace` 文件夹替换原目录。保留已有账号。
2. 重启 HA，刷新浏览器或重新打开手机应用。页面仍是旧版时[检查卡片资源](dashboard.md#卡片加载失败)。
3. 使用了蓝图的用户，在 **设置 → 自动化与场景 → 蓝图** 中点对应蓝图右侧 **⋮ → 重新导入蓝图**。手动安装的用户更新原路径下的 YAML。检查既有自动化的账号、提醒范围和通知渠道。

## 检查同步

打开侧边栏的 **裹迹**。有多个账号时，从顶部选一个。图中选了「菜鸟 · 日常」，**账号状态** 显示正常，下面可以看到派送中和运输中各一件。

<img src="../assets/guides/account.png" width="600" alt="裹迹卡片实测示例，顶部切换账号，刷新当前账号，点账号状态或下方快递查看详情">

- **没看到侧边栏入口**　先检查集成是否已加载，刷新浏览器或重新打开手机应用。仍没有时按[侧边栏修复步骤](dashboard.md#侧边栏没有裹迹)操作。
- **看不到期望的包裹**　点「刷新当前账号」，检查账号状态，清空搜索，选择「全部」。菜鸟或淘宝还要检查[本账号、关联号码和待确认](dashboard.md#账号筛选与包裹归属)。一个账号每分钟可手动刷新一次。
- **看到商品，没看到运单**　[待发货订单](dashboard.md)会单独列出，暂时没有可供跟踪的物流标识。已有运单时可点商品看轨迹、[添加个人备注](dashboard.md#我的包裹备注)或[隐藏包裹](dashboard.md#物流弹窗与隐藏包裹)。

## 把卡片放到首页

打开可编辑的仪表盘，点 **编辑 → 添加卡片**，搜索「裹迹」。选「概览」并在卡片编辑器中设置 **整卡固定高度**。如果习惯手动添加，把下面这段放进卡片的 YAML 编辑器。

```yaml
type: custom:guotrace-card
title: 我的快递
display_mode: overview
layout: list
density: compact
group_by: none
show_group_heading: false
show_timeline: false
show_images: false
show_tracking: false
card_padding: 10
font_scale: 0.95
fixed_height: 480
```

<img src="../assets/guides/overview.png" width="600" alt="固定 480 像素的概览卡片，用虚构数据展示两件快递及查看全部入口">

此例省略商品图、运单号和列表里的轨迹入口，点商品仍可打开详情。想随内容伸缩，把 `fixed_height` 改为 `0`。放在公共屏幕时，建议使用[仅数量模式](dashboard.md#仅数量模式)，避免展示商品和物流正文。

## 让快递主动提醒你

- **有快递就通知**　用[包裹动态提醒蓝图](automation.md#导入和创建自动化)，选一个账号，跟踪标识留空。只需 HA 通知时可以跳过音箱设置。
- **只关注一件礼物**　[点包裹右上角的星标](automation.md#在卡片上关注快递)，蓝图选择「只提醒已关注」和「每次物流更新」。不要把真实运单号或取件码填进蓝图。
- **还有疑问**　先看[卡片设置](dashboard.md)和[自动化排查表](automation.md#验证与排查)。提交问题时只描述版本、步骤和脱敏错误类别。
