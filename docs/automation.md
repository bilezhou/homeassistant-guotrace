# 待取件提醒

[返回首页](../README.md) · [查看蓝图源码](../blueprints/automation/guotrace/pickup_reminder.yaml)

**[导入到我的 Home Assistant](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml)**

蓝图会比较同一账号的两次有效读数。待取件从 1 件增加到 3 件时，默认在 HA 通知栏显示「新增 2 件待取，当前共 3 件」。再次增加时更新原通知，数量减少时不发送消息。登录、手机号、运单号和取件码都不需要填入蓝图。

## 三步启用

1. 先添加裹迹账号，确认在设备页面能看到有数字的「待取件」传感器。
2. 点上方导入链接，预览后确认。在 **设置 → 自动化与场景 → 蓝图** 找到「裹迹 · 新增待取件提醒」，点击创建自动化。
3. 选择该账号的「待取件」，保留默认通知或在「提醒动作」里选择手机通知，保存并启用。请核对传感器名称，同一账号还有总数和其他状态。

链接打不开时，可以在蓝图页面的「导入蓝图」中粘贴下面的地址。

```text
https://github.com/bilezhou/homeassistant-guotrace/blob/main/blueprints/automation/guotrace/pickup_reminder.yaml
```

若 HA 无法访问 GitHub，将仓库里的 `blueprints/automation/guotrace/pickup_reminder.yaml` 放到 HA 配置目录下的同一路径，然后重新加载自动化。

## 想改成手机通知

选好自己的通知动作，在消息字段填写下面的模板即可。修改默认动作会替换原有的 HA 通知。想两种都收到，可以在动作列表中追加一条手机通知。

```jinja2
当前有 {{ trigger.to_state.state | int(0) }} 件包裹待取，回家时记得带上。
```

## 提醒的边界

- 首次出现读数、从 `unknown` 或 `unavailable` 恢复以及只变更属性时都会跳过。请等下一次真实数量增加再验证。「运行动作」没有这次状态变化的上下文。
- 传感器按账号计数。给不同账号分别创建自动化时，一件多人可见的包裹可能触发多条通知。
- 这条规则比较两次同步的数量。如果新增和取走的件数相同，不会提醒。平台暂时少报后恢复也可能引起提醒。
- 需要其他提醒时，每个账号还提供总数、进行中、运输中、派送中、已完成、异常、未知数量和最近同步时间等传感器。

[Home Assistant 蓝图说明](https://www.home-assistant.io/docs/blueprint/schema/) · [状态触发器](https://www.home-assistant.io/docs/automation/trigger/#state-trigger)
