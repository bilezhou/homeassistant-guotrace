# 包裹自动化与小爱音箱播报

> 本页适用于已停维的原 HA 集成「裹迹」。使用「裹迹 Docker」的用户请看 [Docker 版对应教程](../docker/automation.md)。

[返回首页](../README.md) · [选择蓝图](../blueprints/README.md) · [导入步骤](#导入和创建自动化) · [星标关注](#在卡片上关注快递) · [指定包裹](#跟踪指定包裹的物流更新) · [验证与排查](#验证与排查)

**蓝图是一份可以重复使用的自动化模板。** 导入一次后，你可以用同一份蓝图建多条自动化。例如，家里的快递到站时让小爱播报，另一条只把某件礼物的运输进度发送到手机。每条自动化单独保存、启用或停用。

[![一键导入提醒蓝图](../assets/add-blueprint.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml)

**不确定怎么选？** 已安装裹迹 v0.8.17 或更新版本，推荐使用上面的「包裹动态提醒」。先选一个账号，其他项目保留默认值，就能在 HA 通知栏收到新增待取件提醒。没有音箱也能使用。

| 我想收到的提醒 | 选择 |
| --- | --- |
| 家里有快递可以取了 | [新增待取件](#有快递到驿站时让小爱提醒)，跟踪标识留空。哪怕同时取走另一件，总数不变也能提醒 |
| 只关心一件或几件快递 | [点星标关注](#在卡片上关注快递)，选「只提醒已关注」和「每次物流更新」 |
| 大部分快递都想跟踪，偶尔跳过几件 | 在「关注设置」开启对应账号的自动关注，再点 ★ 取消个别包裹，蓝图选「只提醒已关注」 |
| 白天播报，晚上保持安静 | [选择通知渠道和勿扰时段](#选择通知渠道和勿扰时段)，支持跨午夜 |
| 希望只在开始派送或状态变化时收到通知 | 将「提醒时机」改为「开始派送」或「新包裹或状态变化」 |
| 目前用的是 v0.8.16，或只看数量 | 选[新增待取件提醒](#按待取数量提醒)，仅在待取总数增加时提醒，例如从 1 件变为 2 件。也可复制[旧版小爱示例](#旧版也能用的小爱播报) |

## 导入和创建自动化

先用管理员账号打开 HA。检查侧边栏「裹迹」能看到正常同步的账号。若刚从旧版升级，需更新完整集成、重启 HA 并刷新页面。单独换卡片无法生成物流事件。

1. 点击[一键导入包裹动态提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml)。第一次使用 My Home Assistant 时填写自己平时访问 HA 的地址。确认打开的是自己的 HA。
2. 点 **预览**，核对名称「裹迹 · 包裹动态提醒」和来源仓库 `bilezhou/homeassistant-guotrace`，点 **导入蓝图**。如果之前已导入，直接进入下一步。
3. 前往 **设置 → 自动化与场景 → 蓝图**，也可[直接打开蓝图列表](https://my.home-assistant.io/redirect/blueprints/)。点刚导入的蓝图，在自动化编辑器中填写下方选项。
4. 点 **保存**，输入容易辨认的名称，再次保存。回到「自动化」列表确认新规则已启用。以后要调整提醒，在这里打开相应的自动化修改。

<img src="../assets/guides/import.png" width="600" alt="操作示意图，预览地址、导入包裹动态提醒、点击蓝图名称创建自动化">

<details>
<summary>按钮打不开、HA 无法访问 GitHub 或需要更新旧蓝图</summary>

**手动导入**　在蓝图页右下角点「导入蓝图」，将下面一整行粘贴到地址栏，预览并导入。

```text
https://github.com/bilezhou/homeassistant-guotrace/blob/main/blueprints/automation/guotrace/parcel_updates.yaml
```

**离线安装**　在可访问 GitHub 的设备下载[蓝图原文件](https://raw.githubusercontent.com/bilezhou/homeassistant-guotrace/main/blueprints/automation/guotrace/parcel_updates.yaml)，放到 HA 配置目录下的 `blueprints/automation/guotrace/parcel_updates.yaml`。注意保存 YAML 原文，避免把网页保存成文件。在 HA 工具的 YAML 页面重新加载自动化后，再打开蓝图列表。

**更新蓝图**　HACS 更新集成后，已导入的蓝图仍需单独更新。先备份，检查更新说明，再在对应蓝图右侧 **⋮ → 重新导入蓝图**。已有自动化会引用更新后的模板，请核对各条规则的选项。手动放入文件的用户也可更新原路径文件再重新加载。[HA 官方导入与更新说明](https://www.home-assistant.io/docs/automation/using_blueprints/)

</details>

## 在卡片上关注快递

需要 **裹迹 v0.8.20 和新版「裹迹 · 包裹动态提醒」蓝图**。看不到「跟踪范围」时，请在蓝图右侧点 **⋮ → 重新导入蓝图**，或手动更新原路径文件。已有的自动化会保留原来的范围，需要打开它修改并保存一次。

1. 在蓝图中选一个账号，例如「菜鸟 · 日常」，把 **跟踪范围** 改成 **只提醒已关注（卡片管理）**。无需填写跟踪标识。提醒时机选 **每次物流更新**，再按下节配置渠道并保存。每个账号可建一条或多条规则。
2. 用 HA 管理员打开侧边栏「裹迹」，点 **☆** 关注，点 **★** 取消。多个平台都能查到同一运单时，点星标后再选择对应账号。点 **只看已关注** 可以筛选，再点一次退出。未关注任何件时，这条规则不会发消息。

   <img src="../assets/guides/follow-card.png" width="580" alt="模拟包裹列表，金色实心星表示已关注，空心星表示未关注，上方可筛选">

3. 想默认关注某账号的全部快递，在完整卡片点 **关注设置**，点对应账号的 **全部关注 · 关** 切到 **开**。仅影响该账号当前和未来有有效运单号、归属明确的包裹。开关默认关闭，操作本身不播报。

   <img src="../assets/guides/follow-settings.png" width="580" alt="关注设置中按账号开启自动关注全部快递">

4. **单件优先**。即使开启全部关注，也可排除个别快递。关闭全部关注时，手动选中的包裹仍会提醒。想让某件重新跟随账号开关，打开详情，在「物流关注」里点 **恢复默认**。

关注列表由本机管理员共享，分别保存在各个裹迹账号下。它与个人备注互相独立。隐藏件、关联号码、待确认和无运单订单不触发星标提醒。取消星标不会停止其他「账号全部或手填标识」规则或按数量提醒。如果同一运单跨账号都被关注，请保留一个账号的提醒以减少重复。

## 选择通知渠道和勿扰时段

在「包裹动态提醒」的 **通知渠道** 中勾选一个或多个渠道，再指定接收设备。下图演示白天跟踪指定包裹的所有进度。

<img src="../assets/guides/follow-blueprint.png" width="600" alt="选择只提醒已关注、每次物流更新、TTS、手机和邮件，设置夜间十点到早晨七点勿扰">

| 勾选渠道 | 还要填写什么 |
| --- | --- |
| 小爱音箱 | 在「小爱音箱」选支持播报的设备，[先用固定文字测试](#单独测试小爱音箱) |
| 通用 TTS 音箱 | 展开「通用 TTS、手机与邮件设置」，选择 [TTS 语音服务](https://www.home-assistant.io/integrations/tts/) 和播放器。避免给同一音箱重复配置两种播报 |
| 手机推送 | 在 HA 的「工具 → 动作」找 [Companion App 通知动作](https://companion.home-assistant.io/docs/notifications/notifications-basic/)，把完整名称填入「手机通知动作」，例如 `notify.mobile_app_my_phone`，每行一个 |
| 邮件通知 | 先在 HA 配置 [SMTP](https://www.home-assistant.io/integrations/smtp/)，选择收件人对应的通知实体。若 HA 只提供旧式邮件动作，在旧版邮件栏填 `notify.family_mail` 一类的实际动作名。两种方式选一种，无需在蓝图填邮箱密码 |
| HA 通知或其他提醒动作 | 默认显示 HA 通知。保留这个选项才能执行下方自定义动作，消息填 `{{ parcel_message }}`，支持[其他通知方式](#其他通知方式) |

**勿扰时段**　在任一新版蓝图展开「勿扰时段」，开启后按 HA 本地时间生效。默认时段为 22:00 至次日 07:00，22:00 起跳过所有渠道，07:00 恢复。也支持 12:00 到 13:00 的午休。开关默认关闭，起止相同不静默。期间仍同步物流，结束后不会补发。每条自动化单独设置。

**想让手机全天收消息、音箱只在白天响？** 用同一蓝图建两条规则，第一条只选手机推送并关闭勿扰，第二条只选音箱并开启勿扰。两条都选「只提醒已关注」，以后只改星标即可。

## 有快递到驿站时让小爱提醒

在自动化编辑器里按图填写。下面用虚构的「菜鸟 · 日常」账号和客厅音箱演示。页面布局可能随 HA 版本变化，以字段名称为准。

<img src="../assets/guides/pickup.png" width="600" alt="示例表单，裹迹账号选菜鸟日常，标识留空，新增待取件时使用客厅小爱音箱并保留 HA 通知">

| 字段 | 怎么填 |
| --- | --- |
| 裹迹账号 | 选要监控的一个账号。要监控家人的另一个账号，用同一蓝图再建一条自动化 |
| 跟踪范围 | 要提醒全账号，选「账号全部或手填标识」并留空标识。只想跟踪星标包裹，请选「只提醒已关注」 |
| 通知渠道 | 勾选「小爱音箱」。如需同时收到 HA 通知，保留「HA 通知或其他提醒动作」 |
| 提醒时机 | 保留 **新增待取件**。驿站、快递柜和其他待取件都能触发 |
| 小爱音箱 | 选择支持 [Xiaomi Miot Auto 播报动作](https://github.com/al-one/hass-xiaomi-miot/blob/master/custom_components/xiaomi_miot/services.yaml) 的一台或多台音箱。找不到时先做下面的单独测试 |
| 其他提醒动作 | 默认在 HA 通知栏显示，后续更新同一条通知。只要播报可选好音箱后清空此处。请至少保留一种通知方式 |

保存并启用后，两件一起到驿站时会播报「2 件快递到驿站了，请记得取件」。明确放入快递柜时会说快递柜，地点不明时只提醒可以取件。

### 单独测试小爱音箱

在 **设置 → 工具 → 动作**（部分版本叫「开发者工具 → 动作」）搜 `xiaomi_miot.intelligent_speaker`。找到后切换到 YAML 模式，粘贴下面的测试动作，替换为自家音箱的实体 ID，确认方便出声时点「执行动作」。`execute: false` 用于朗读文字。找不到该动作时，先检查音箱所属集成，或改用[其他通知方式](#其他通知方式)。

```yaml
action: xiaomi_miot.intelligent_speaker
data:
  entity_id: media_player.living_room_xiaoai
  text: 有快递到驿站了，回家记得取件。
  execute: false
```

## 跟踪指定包裹的物流更新

以下为手填方式，适合希望单独给一件快递设置专属动作的用户。跟踪范围选择「账号全部或手填标识」。日常使用可直接[点星标](#在卡片上关注快递)。

1. 使用 HA 管理员打开裹迹，在顶部选中对应账号。点开有运单号的包裹，展开 **自动化 · 跟踪这件快递**，点 **复制标识**。浏览器不允许直接复制时，手动复制选中的文字。

   <img src="../assets/guides/tracking-id.png" width="570" alt="虚构包裹的实际卡片弹窗，在我的备注下面展开自动化，点击跟踪标识右侧的复制标识">

2. 在新蓝图中选相同账号，把标识贴进「包裹跟踪标识」。多个标识可一行一个，也可用逗号分开。不要粘贴运单号、取件码或账号凭据。跨账号请分别创建自动化。
3. 选择 **每次物流更新**。例如快递仍是「运输中」，但从「已离开上一站」更新为「已到达下一站」也会通知。若只需要派送、待取、签收等状态改变，请选「新包裹或状态变化」。
4. 选好音箱或其他通知动作，保存并启用。停止跟踪其中一件时删除对应的一行。**最后一个标识删空会改为跟踪整个账号**，所以结束跟踪时请直接停用这条自动化。

<img src="../assets/guides/watch.png" width="600" alt="示意表单中两件快递的跟踪标识分两行填写，选择每次物流更新">

| 提醒时机 | 例子 |
| --- | --- |
| 新增待取件 | 快递刚入柜，或刚到驿站 |
| 开始派送 | 从运输中变为派送中 |
| 仅异常或退回 | 包裹出现异常或被退回 |
| 仅签收或取件完成 | 已在跟踪的包裹更新为已签收或已取件 |
| 新包裹或状态变化 | 新发现一件运输中的包裹、进入派送或完成签收。同一运输阶段经过下一站时跳过 |
| 每次物流更新 | 包含上一项，也关注运输中等未结束包裹的新节点，例如揽收、发往下一站、到达网点 |

**什么时候会收到消息**　裹迹默认每 15 分钟同步一次，在同步发现变化时触发。两次同步之间经过多站时只比较最新记录，无法保证逐条或与平台 App 同秒送达。一次同步匹配多个包裹时合并播报。想区分具体哪个包裹，可为每件分别建一条自动化，在自定义动作的消息前加一个自己选择的称呼。

**去重与隐私**　新蓝图按运单比较。即使刚好取走一件又新增一件，待取总数不变，也能提醒新增的那件。首次加载、重启后的首份数据、后台补读的历史订单和未变化的同步不补播。已隐藏的包裹、关联号码、归属待确认的包裹和无运单号订单都不触发。平台返回的阶段、时间或文案有变时才可能产生新进度。不同账号中各自可见的同一运单可能分别提醒。

事件 `guotrace_parcels_changed` 包含账号配置条目标识 `entry_id` 和变化列表 `changes`。各项提供跟踪标识 `id`、状态 `status`、变化类型 `change`、标准化节点 `milestone` 和 v0.8.20 增加的布尔值 `followed`。旧版未提供该字段时，「只提醒已关注」会保持静默。请勿公开跟踪标识。事件和默认播报不包含运单号、商品名、地址、取件码、备注或物流原文。所选通知服务会收到配置的播报文字。

## 其他通知方式

使用新版蓝图时勾选「HA 通知或其他提醒动作」，在 **其他提醒动作 → 添加动作** 中选通知服务，消息字段填 `{{ parcel_message }}`。也可以点对应动作右上角 **⋮ → 编辑 YAML**，粘贴下面其中一段。保留原动作会同时收到 HA 通知。只有这个蓝图提供 `parcel_message` 变量，在工具里单独测试时请把变量换成一句固定文字。已在通知渠道中单独开启的设备无需再添加一次。

**通用音箱**　需要一项已配置好的 [HA 文字转语音服务](https://www.home-assistant.io/integrations/tts/) 和一个能播放其音频的播放器。请替换两处实体。用通用 TTS 时把蓝图里的小爱选择留空，避免同一音箱重复播放。

```yaml
action: tts.speak
target:
  entity_id: tts.example
data:
  media_player_entity_id: media_player.living_room
  message: "{{ parcel_message }}"
  cache: false
```

**手机推送**　从开发者工具选择自己的 [Companion App 通知动作](https://companion.home-assistant.io/docs/notifications/notifications-basic/)，替换示例名称。

```yaml
action: notify.mobile_app_example
data:
  title: 裹迹
  message: "{{ parcel_message }}"
```

## 离开驿站后刷新账号

如果已经在 HA 设置好驿站区域和手机定位，可以在离开时刷新一次，减少回家播报旧数量的情况。

1. 创建自动化，触发器选「区域」，选择自己的人员实体、驿站区域和「离开」。
2. 添加延时 2 分钟，让平台有时间回传取件结果。
3. 添加 [homeassistant.update_entity](https://www.home-assistant.io/integrations/homeassistant/) 动作，目标选择对应账号的「最近更新」传感器。每个账号选一个即可。下例可粘贴到新自动化的 YAML 编辑器。请替换示例中的人员、区域和传感器实体。

```yaml
alias: 裹迹 · 离开驿站后刷新账号
triggers:
  - trigger: zone
    entity_id: person.example
    zone: zone.example_station
    event: leave
actions:
  - delay: "00:02:00"
  - action: homeassistant.update_entity
    target:
      entity_id: sensor.example_guotrace_last_update
```

保存后运行一次动作，在「取件工具 → 同步记录」核对结果。该动作请求更新账号，平台未回传时数量可能暂时不变。请勿循环刷新。确认拿到包裹后，也可以由管理员在详情手动标记已取。

## 验证与排查

<img src="../assets/guides/notify.png" width="600" alt="先试音箱或手机，再监听包裹变化事件，最后检查自动化运行轨迹">

1. **测设备**　在 [HA 工具](https://www.home-assistant.io/docs/tools/dev-tools/) 的「动作」页用固定文字测试音箱或手机。只用 HA 默认通知的用户可以跳过。
2. **等一次新变化**　在「事件」页的监听区填入 `guotrace_parcels_changed`，点「开始监听」。平台有新进度时，在裹迹选好账号并点「刷新当前账号」，或等自动同步。看完停止监听。请勿对外分享事件原文。
3. **查运行轨迹**　打开已保存的自动化，查看最近一次运行的触发、条件和动作。直接点「运行动作」时没有真实的快递事件，无法测试包裹筛选。[HA 官方排查说明](https://www.home-assistant.io/docs/automation/troubleshooting/)

| 遇到的问题 | 先检查 |
| --- | --- |
| 找不到蓝图或没有自动化 | 检查是否点了「导入蓝图」，以及导入后是否又创建、保存并启用了自动化 |
| 已关注却没声音 | 检查蓝图的账号与星标账号是否相同，是否选了「只提醒已关注」及需要的提醒时机，是否已勾选渠道并选择目标，当前是否处于勿扰时段 |
| 找不到「复制标识」 | 使用管理员账号，选单个账号，在完整卡片中打开有运单号、归属本账号的包裹。仅数量卡片和无运单订单没有此入口 |
| 看到物流，但监听不到事件 | 核对已更新后台并重启、账号同步正常，且变化发生在首次同步之后。刚启动、同一节点重复同步、已隐藏包裹不触发 |
| 收到事件，自动化没执行 | 检查账号和标识是否匹配，条件是否选择了正确阶段。运输途中换站需选「每次物流更新」 |
| HA 通知正常，小爱没声音 | 先[单独测试小爱](#单独测试小爱音箱)，核对实体和播报动作是否可用，检查音箱的音量及勿扰设置 |
| 收到两次提醒 | 检查是否同时启用了两种蓝图，或同一运单在两个已监控账号中出现。检查是否让同一音箱同时使用小爱动作与通用 TTS |

## 旧版也能用的小爱播报

v0.8.16 可直接使用下面的自动化。打开 **设置 → 自动化与场景 → 创建自动化 → 创建新的自动化 → 编辑 YAML**，替换两处实体。选择要监控的那一个账号的「待取件」传感器，以及支持上述动作的小爱音箱。该传感器同时统计驿站、快递柜等场景，所以播报采用通用的「待取」措辞。

```yaml
alias: 裹迹 · 新增待取时小爱播报
triggers:
  - trigger: state
    entity_id: sensor.example_ready_for_pickup
    to: null
conditions:
  - condition: template
    value_template: >-
      {{ trigger.from_state is not none and trigger.to_state is not none
         and is_number(trigger.from_state.state) and is_number(trigger.to_state.state)
         and trigger.to_state.state | int(0) > trigger.from_state.state | int(0) }}
actions:
  - action: xiaomi_miot.intelligent_speaker
    data:
      entity_id: media_player.living_room_xiaoai
      execute: false
      text: >-
        新增 {{ trigger.to_state.state | int(0) - trigger.from_state.state | int(0) }} 件待取快递，
        现在一共有 {{ trigger.to_state.state | int(0) }} 件可以取了。
mode: queued
max: 5
```

## 按待取数量提醒

[返回首页](../README.md) · [查看蓝图源码](../blueprints/automation/guotrace/pickup_reminder.yaml)

**[导入到我的 Home Assistant](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml)**

蓝图会比较同一账号的两次有效读数。待取件从 1 件增加到 3 件时，默认在 HA 通知栏显示「新增 2 件待取，当前共 3 件」。再次增加时更新原通知，数量减少时不发送消息。登录、手机号、运单号和取件码都不需要填入蓝图。

### 三步启用

1. 先添加裹迹账号，确认在设备页面能看到有数字的「待取件」传感器。
2. 点上方导入链接，预览后确认。在 **设置 → 自动化与场景 → 蓝图** 找到「裹迹 · 新增待取件提醒」，点击创建自动化。
3. 选择该账号的「待取件」，保留默认通知或在「提醒动作」里选择手机通知，保存并启用。请核对传感器名称，同一账号还有总数和其他状态。

链接打不开时，可以在蓝图页面的「导入蓝图」中粘贴下面的地址。

```text
https://github.com/bilezhou/homeassistant-guotrace/blob/main/blueprints/automation/guotrace/pickup_reminder.yaml
```

若 HA 无法访问 GitHub，将仓库里的 `blueprints/automation/guotrace/pickup_reminder.yaml` 放到 HA 配置目录下的同一路径，然后重新加载自动化。

### 想改成手机通知

选好自己的通知动作，在消息字段填写下面的模板即可。修改默认动作会替换原有的 HA 通知。想两种都收到，可以在动作列表中追加一条手机通知。

```jinja2
当前有 {{ trigger.to_state.state | int(0) }} 件包裹待取，回家时记得带上。
```

### 提醒的边界

- 首次出现读数、从 `unknown` 或 `unavailable` 恢复以及只变更属性时都会跳过。请等下一次真实数量增加再验证。「运行动作」没有这次状态变化的上下文。
- 传感器按账号计数。给不同账号分别创建自动化时，一件多人可见的包裹可能触发多条通知。
- 这条规则比较两次同步的数量。如果新增和取走的件数相同，不会提醒。平台暂时少报后恢复也可能引起提醒。
- 需要其他提醒时，每个账号还提供总数、进行中、运输中、派送中、已完成、异常、未知数量和最近同步时间等传感器。

[Home Assistant 蓝图说明](https://www.home-assistant.io/docs/blueprint/schema/) · [状态触发器](https://www.home-assistant.io/docs/automation/trigger/#state-trigger)
