# 包裹自动化与小爱音箱播报

[返回首页](../README.md) · [导入包裹动态提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml) · [查看动态提醒蓝图](../blueprints/automation/guotrace/parcel_updates.yaml)

| 我想收到的提醒 | 选择 |
| --- | --- |
| 家里有快递可以取了 | 在「包裹动态提醒」里选择账号，跟踪标识留空，保留「新增待取件」 |
| 只关心一件或几件快递 | 在[跟踪指定包裹的物流更新](#跟踪指定包裹的物流更新)里复制标识，选择「每次物流更新」 |
| 希望只在开始派送或状态变化时收到通知 | 将「提醒时机」改为「开始派送」或「新包裹或状态变化」 |
| 目前用的是 v0.8.16 | 用[按待取数量提醒](#按待取数量提醒)的蓝图，或直接复制[小爱示例](#旧版也能用的小爱播报) |

## 有快递到驿站时让小爱提醒

**要求**　裹迹 v0.8.17 或更新版本，更新完整集成后重启 HA 并重新加载仪表盘。单独替换前端无法生成包裹变化事件。

1. 在 **开发者工具 → 动作** 搜索 `xiaomi_miot.intelligent_speaker`。如果用的是 [Xiaomi Miot Auto](https://github.com/al-one/hass-xiaomi-miot/blob/master/custom_components/xiaomi_miot/services.yaml) 并能找到这个动作，可以先用下方示例测试音箱。
2. 点击上方 **导入包裹动态提醒**。在 **设置 → 自动化与场景 → 蓝图** 找到「裹迹 · 包裹动态提醒」，选择创建自动化。如果一键导入打不开，可在「导入蓝图」里粘贴 [GitHub 蓝图地址](https://github.com/bilezhou/homeassistant-guotrace/blob/main/blueprints/automation/guotrace/parcel_updates.yaml)。
3. 选择一个裹迹账号，跟踪标识留空，提醒时机选 **新增待取件**，选择小爱音箱。默认还会发一条 HA 通知。只想听播报可以清空「其他提醒动作」。
4. 保存并启用。新增两件驿站待取时，小爱会说「2 件快递到驿站了，请记得取件」。明确为快递柜时会播报快递柜，地点不明时只提醒有快递可取。

下面是**在开发者工具中测试音箱**的动作。把示例实体改成自己的小爱音箱。`execute: false` 用于朗读文字，不执行语音指令。若没有这个动作，先检查音箱所属集成，也可跳到[其他通知方式](#其他通知方式)。

```yaml
action: xiaomi_miot.intelligent_speaker
data:
  entity_id: media_player.living_room_xiaoai
  text: 有快递到驿站了，回家记得取件。
  execute: false
```

## 跟踪指定包裹的物流更新

1. 使用 HA 管理员打开裹迹，在顶部选中对应账号。点开有运单号的包裹，展开 **自动化 · 跟踪这件快递**，点 **复制标识**。浏览器不允许直接复制时，手动复制选中的文字。
2. 在新蓝图中选相同账号，把标识贴进「包裹跟踪标识」。多个标识可一行一个，也可用逗号分开。不要粘贴运单号、取件码或账号凭据。跨账号请分别创建自动化。
3. 选择 **每次物流更新**。例如快递仍是「运输中」，但从「已离开上一站」更新为「已到达下一站」也会通知。若只需要派送、待取、签收等状态改变，请选「新包裹或状态变化」。

**什么时候会收到消息**　裹迹默认每 15 分钟同步一次，在同步发现变化时触发。两次同步之间经过多站时只比较最新记录，无法保证逐条或与平台 App 同秒送达。一次同步匹配多个包裹时合并播报。想区分具体哪个包裹，可为每件分别建一条自动化，在自定义动作的消息前加一个自己选择的称呼。

**去重与隐私**　新蓝图按运单比较。即使刚好取走一件又新增一件，待取总数不变，也能提醒新增的那件。首次加载、重启后的首份数据、后台补读的历史订单和未变化的同步不补播。已隐藏的包裹、关联号码、归属待确认的包裹和无运单号订单都不触发。平台返回的阶段、时间或文案有变时才可能产生新进度。不同账号中各自可见的同一运单可能分别提醒。

事件 `guotrace_parcels_changed` 包含账号配置条目标识 `entry_id` 和变化列表 `changes`。各项只有跟踪标识 `id`、状态 `status`、变化类型 `change` 和标准化节点 `milestone`。跟踪标识只用于本机匹配，不能当作诊断信息公开。事件和默认播报不包含运单号、商品名、地址、取件码、备注或物流原文。音箱、手机和 TTS 服务会收到你配置的播报文字。

## 其他通知方式

在「包裹动态提醒」的 **其他提醒动作** 里添加动作，消息字段填 `{{ parcel_message }}`。下面每个示例都可单独用于一个动作的 YAML 编辑器。用通用 TTS 时把蓝图里的小爱选择留空，避免同一音箱重复播放。发送到手机时，也可以同时保留小爱音箱。

**通用音箱**　需要一项已配置好的 [HA 文字转语音服务](https://www.home-assistant.io/integrations/tts/) 和一个能播放其音频的播放器。请替换两处实体。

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

**验证**　先用一句固定文字测试通知或播报动作。手动点「运行动作」没有真实的包裹变化事件，不能证明筛选是否生效。可在 **开发者工具 → 事件** 监听 `guotrace_parcels_changed`，等下次有真实更新后，核对自动化的运行轨迹。请勿分享原始事件或带个人信息的截图。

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
