# 快递提醒蓝图

> 本页适用于已停维的原 HA 集成「裹迹」。使用「裹迹 Docker」的用户请看 [Docker 版对应教程](../docker/automation.md)。

[返回首页](../README.md) · [导入图解](../docs/automation.md#导入和创建自动化) · [提醒排查](../docs/automation.md#验证与排查)

| 选择 | 适合的场景 | 导入 |
| --- | --- | --- |
| [包裹动态提醒](automation/guotrace/parcel_updates.yaml) | 选一个账号，跟踪到站、派送、签收或每次物流更新。可只跟踪星标件 | [导入动态提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fparcel_updates.yaml) |
| [待取数量提醒](automation/guotrace/pickup_reminder.yaml) | 只在待取数量增加时通知。取走一件又到一件，总数不变时不会提醒 | [导入数量提醒](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbilezhou%2Fhomeassistant-guotrace%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fguotrace%2Fpickup_reminder.yaml) |

导入后，在 **设置 → 自动化与场景 → 蓝图** 中选择模板，填写选项，保存并启用自动化。同一场景选一份蓝图即可，避免重复通知。

[让小爱播报](../docs/automation.md#有快递到驿站时让小爱提醒) · [只提醒关注的快递](../docs/automation.md#在卡片上关注快递) · [多渠道和夜间勿扰](../docs/automation.md#选择通知渠道和勿扰时段)
