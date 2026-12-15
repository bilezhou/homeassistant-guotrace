# 裹迹更新日志

[返回首页](README.md) · [如何升级](docs/start.md#升级裹迹) · [文档与维护](#文档与维护) · [完整提交记录](https://github.com/bilezhou/homeassistant-guotrace/commits/main/)

升级前请备份 HA 配置。更新集成后重启 HA，再刷新浏览器。保留已有账号，已导入的蓝图需单独更新。

## 0.9.14 · 2026-12-15

- 修复菜鸟和淘宝部分自提柜包裹在取走后仍显示待取的问题。需要先有入柜记录，之后又有明确签收并妥投的独立记录。仅入柜、代收或提醒取件仍保留待取。
- 菜鸟的快捷登录入口标明通过淘宝订单读取菜鸟物流，登录方式和优先级不变。
- 京东「最近更新」增加 `jd_order_state`，区分空列表、页面加载失败、缺少运单和动态渲染不可用。仅有明确待发货订单时，不再因尚未产生运单而把全部包裹数显示为未知。

## 0.9.13 · 2026-12-15

- 完整页为管理员增加「登录管理」。按账号查看最近一次同步结果、官网入口和原账号配置位置，区分登录失效、官网验证、限流和连接失败。首页提醒也能直接查看登录方式。
- 京东可以选填同一账号另一端的登录。两端独立验证，主登录明确失效且备用端能核实订单时才切换。区分最近登录更新与最近备用切换。
- 所有平台在保存登录更新前核对账号配置，防止旧同步覆盖刚刚重新认证的新登录。原有 Cookie 优先、实验扫码和丰巢短信入口不变。

## 0.9.12 · 2026-12-15

- 拼多多待取件缺码时尝试从订单驿站和快递助手补齐。核对账号、订单和运单，遇到拆单不清、隐藏码或状态冲突时跳过。清单和详情标明可用的取件码来源。
- 完整页新增「取件工具」。可以查看近七天完成趋势、常用驿站和到站时段，粘贴一条短信确认补录，或为驿站设置个人别名。
- 管理员可在待取包裹详情中手动标记已取，也可撤销。同步更新家庭卡片与数量传感器，保留原始物流。
- 管理员可以查看各账号最近 16 次同步摘要。账号选项新增「空闲时降低同步频率」，默认关闭。

## 0.9.11 · 2026-12-15

- 拼多多驿站列表为空时，也能从本账号待收货订单的物流详情读取取件码、站点和轨迹。优先核对有取件提示的订单，沿用每个账号的补查数量设置。
- 点开拼多多待取件时，即使已有菜鸟轨迹，也会尝试按当前订单核实。拼多多返回了有效轨迹时替换补查记录，避免重复展示。菜鸟仍只补物流。
- 仅在订单号、运单号及最新到站记录能对应时使用详情里的驿站码。遇到已取、拆单归属不清、隐藏码或需要验证时不从该页补码。

## 0.9.10 · 2026-12-15

- 修复菜鸟和淘宝物流详情中的状态码覆盖取件码、或被误当成取件码的问题。详情明确隐藏取件码时，禁止从同条轨迹文字回填。
- 拼多多包裹有菜鸟补查轨迹但没有取件码时，卡片和取件清单会提示补查范围。已有拼多多取件码仍可正常查看和复制。

## 0.9.9 · 2026-12-15

- 修复菜鸟、淘宝部分待取件只显示驿站的问题。驿站明确允许展示本单取件码时，单独识别该码。已取、需要短信验证、打码或单号不符时不显示。
- 每个账号可单独开启「数量传感器排除已隐藏包裹」。隐藏和恢复会立即重算相关数量，默认关闭，保留原有自动化行为。
- 京东电脑订单页的请求同时含有同一账号的两套会话时，按已识别的订单页使用电脑端会话。仅粘贴 Cookie 时沿用原规则，不同账号混用仍会被拒绝。

## 0.9.8 · 2026-12-15

- 同城包裹可点标记展开为独立缩略图，放大到顶自动展开。引线指回原扫描城市，件数多时可换组查看。
- 地图模式下，点卡片、标题或商品图片只切换路线。点「查看物流」或「查看完整物流轨迹」才开弹窗。列表模式沿用原操作。
- 选择暂无定位的包裹时清除上一件路线，避免把其他订单的位置当成当前进度。

## 0.9.7 · 2026-12-15

- [包裹地图](docs/dashboard.md#包裹地图)汇总当前筛选内的可定位包裹。滚轮跟随指针缩放，拖动和最小比例受全国视野限制，点击定位或商品图让最新扫描城市居中。
- 相邻城市的标记重叠时合并并显示件数，放大后分开。同城可点「下一件」。实线展示已扫描城市，箭头标方向，虚线展示平台预计方向。只有平台提供预报才展示。
- 增加海湾蓝、青松绿、杏仁橙和鸢尾紫四套[卡片与地图主题](docs/dashboard.md#卡片与地图主题)，支持自动明暗和自定义配色。保留原有账号、登录入口及实体属性格式。

## 0.9.6 · 2026-12-14

- 首次添加、重新配置和登录失效时，首屏都提供对应官网入口和操作步骤。昵称可留空。丰巢直接短信登录。
- 拼多多可在首屏粘贴订单页请求。驿站临时故障时保留其他标签页已核实的包裹，并提示同步不完整。
- 账号配置新增「实体包裹明细」。数量、脱敏和完整三档可选。各状态传感器按同一规则列出运单，新增待发货实体，无单号订单单列。
- 增加登录入口、状态归属和隐私回归测试。明细列表由 HA 记录器跳过，隐藏件不会进入明细。

## 0.9.5 · 2026-12-14

- 修正带驿站前缀的最终妥投记录仍显示待取的问题。只有代收、等待取件或取件码提示时，继续保留待取状态。
- 拼多多驿站接口返回 HTTP 424 时，仍尝试读取当前账号的正常订单页。无法确认的空结果不会显示为同步成功。
- 允许从原账号的「重新配置」入口主动更新登录信息。核对账号身份后更新，保留实体和设置。

## 0.9.4 · 2026-12-14

- 修复驿站代收、本人签收、刚揽收和商家待发货的分类。较早轨迹不会覆盖较新的列表记录，聚合时对比签收和到站时间。
- 京东单运单详情先读取轨迹再判断状态，未发货订单单独归类。兼容带 Priority 属性的正常会话更新，诊断中可查看最近一次自动更新的时间。
- 同一包裹的待取通知明确标注唯一取件码时才补显示。补查不会借用其他账号的取件码。

## 0.9.3 · 2026-12-14

- 取件码支持更多菜鸟、淘宝和拼多多字段。概览优先选用带码的待取记录，单账号互相隔离。没有取件码时提供查看提示。
- 拼多多识别新的物流字段及明确到站的轨迹。修正同一运单既在驿站列表又在历史订单时可能丢失本账号查询依据的问题。
- 淘宝、菜鸟与京东导入时区分复制不完整、平台不匹配与会话被拒。京东不再因残缺的移动端字段忽略有效的电脑端账号。

## 0.9.2 · 2026-12-14

- **拼多多**　运单查询缺少轨迹时，尝试使用当前账号对应的订单号查询。支持驿站、近期和历史订单。弹窗区分补查未开启、来源不可用和暂时暂停。[排查步骤](docs/troubleshooting.md#拼多多某个账号没有轨迹) · [反馈 #4](https://github.com/bilezhou/homeassistant-guotrace/issues/4)
- **菜鸟和淘宝**　可按账号选择将关联号码和待确认包裹计入数量传感器，默认关闭。「最近更新」提供各组总数与待取数。无法识别的首屏和标有后续分页的空首页会提示同步异常。[统计范围与排查](docs/troubleshooting.md#菜鸟或淘宝的数量传感器全为零) · [反馈 #5](https://github.com/bilezhou/homeassistant-guotrace/issues/5)

## 0.9.1 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/4ab17c11c1c9e9f5ced0f0726ac3643dae95c579)

- **[取件清单](docs/dashboard.md#在哪里看取件码)**　集中显示当前筛选范围内的待取件，按驿站排列。同一账号、同一驿站的相同取件码合并显示，保留实际件数。可在卡片编辑器关闭入口。
- **复制取件码**　在不支持剪贴板接口的浏览器中尝试选中复制，受限时提示长按操作。
- **平台范围**　撤下短暂提供的抖音通知导入入口。它无法自动同步个人订单。若试装过 0.9.0 并添加了该实验账号，请先在旧版移除该账号再升级，其他账号无需改动。

## 0.9.0 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/a23f9970f8883cb228fc1438ba03ead7d13c9f1a)

- 新增按取件驿站分组和复制取件码。曾提供基于手动录入和通知实体的抖音清单，已在 0.9.1 撤下。

## 0.8.20 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/04ce6760a3d081eaab2fe628c964d8a47552e8c8)

- **备注与改名**　每件包裹可以[在名称下方显示备注或直接替换名称](docs/dashboard.md#我的包裹备注)。已有备注保留原来的显示方式，清空后恢复商品名。
- **星标关注**　管理员可[关注单件或为整个账号开启自动关注](docs/automation.md#在卡片上关注快递)，也可以单独排除某件快递。
- **提醒与勿扰**　新增「只提醒已关注」、异常和签收提醒。可同时选小爱、通用 TTS、手机、邮件及自定义动作。两份蓝图都支持[跨午夜勿扰](docs/automation.md#选择通知渠道和勿扰时段)。
- **升级提示**　已导入的蓝图需单独更新。要让星标控制通知，请把已有自动化的跟踪范围改为「只提醒已关注」。

## 0.8.19 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/fd51296b5c07b347cada3530fa21446eed5146ec)

- 修复部分浏览器点「保存」没有反应的问题，移除了对表单控件集合可迭代性的依赖。保存失败保留输入，关闭前提醒未保存内容。[兼容性复现 #3](https://github.com/bilezhou/homeassistant-guotrace/issues/3)
- 增加[安装](docs/start.md)和[自动化](docs/automation.md)图解，提供蓝图导入按钮。

<details>
<summary>0.8.18 至 0.8.0　·　物流、账号、卡片与提醒</summary>

## 0.8.18 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/746cc845e0ce08bb2425f0be3ac4a3790ed73d01)

- 识别「已签收，签收人凭取货码签收」等记录，确认取件后重算待取数量并隐藏旧码。保留驿站代签和请凭码取件的提醒。[反馈 #2](https://github.com/bilezhou/homeassistant-guotrace/issues/2)

## 0.8.17 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/db5c18d6e596963acd82c578b7aad5ec4f25e261)

- 支持[整卡固定高度](docs/dashboard.md#整卡固定高度)。例如设为 480 像素，展开内容时下方卡片保持原位。
- 新增[包裹动态提醒](docs/automation.md)，可按账号、单件或多件跟踪到站、派送和物流更新，一次同步合并一条通知。需要同步升级后台。

## 0.8.16 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/2188a727d768c9b22cf17226a0fbd40e3d77834e)

- 淘宝和菜鸟打开详情后，明确的本人或收件人签收记录可以更新列表、待取数量、签收时间和取件码。仅「已签收」或驿站代签仍需核对。[反馈 #2](https://github.com/bilezhou/homeassistant-guotrace/issues/2)

## 0.8.15 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/a40fb8daeaad6e078dbdc5af982f1e7e06a747c4)

- 京东正常同步时可校验并保存平台下发的新 Cookie，重启后继续使用。账号冲突或验证失败时保留原值，旧任务无法覆盖重新认证的结果。
- 有效期由京东决定，不额外发起保活请求。已失效的登录需[重新认证](docs/troubleshooting.md#京东登录会自动续期吗)。

## 0.8.14 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/a7001df94ce1b5f4a5f50c718f154a77aa4a8313)

- 侧边栏和手机默认随页面滚动，长列表分批显示，滑动时推迟重绘。
- 概览默认隐藏已完成及售后完结的记录，无运单号订单仅显示待发货。新增[状态栏、订单列表、商品信息和滚动设置](docs/dashboard.md#卡片设置)。

## 0.8.13 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/27b71a813f1cdad6830f11b10b9796b710da8ad2)

- 支持添加、修改、清空和搜索[个人备注](docs/dashboard.md#我的包裹备注)。备注按 HA 用户和运单在本地保存，公共屏幕可关闭，跨设备编辑冲突时保留先保存的内容。[建议 #1](https://github.com/bilezhou/homeassistant-guotrace/issues/1)

## 0.8.12 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/6fc5155f279c9e73472d2f863e988feeeaa84229)

- 修复拼多多已退款、换货或补寄成功的包裹长期留在「其他」的问题。缺少结束和物流时间时用下单时间筛选，保留天数设为 0 可查看全部。

## 0.8.11 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/a1158a11126c7796532a325995c1ee4eaa41bbce)

- 无运单号的退款成功、取消和已完成订单也按保留天数过滤，搜索和分组同步更新。待发货、在途、待取及退款中的记录保留。

## 0.8.10 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/54c6a7399e0163e8624f6bff1252407c34d16570)

- 添加账号和重新认证优先导入 Cookie，扫码改为默认关闭的实验功能。丰巢使用短信，京东和拼多多保留官网快捷导入。

## 0.8.9 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/874f28d624703f6d084d645fcba4bfcd263e2cc7)

- 区分本地等待超时、淘宝返回过期、等待扫码和等待确认。补充[取件码显示与隐藏说明](docs/dashboard.md#在哪里看取件码)。

## 0.8.8 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/dbbd8f171e98e4df984d8b6afaaf80e22a3d490e)

- 拼多多先同步近期订单，再按账号自动翻页读取官网可见的历史。无运单号订单单列，不计入包裹数。
- 京东电脑版空白页可尝试动态加载，临时失败时标明上次成功时间，最多保留一小时。[运行条件](docs/troubleshooting.md#拼多多历史订单与京东动态加载)

## 0.8.7 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/5a02e1bf93e2e596950d26431bf0907f21755e02)

- 补齐拼多多待发货订单，隔离账号会话并核验订单页账号。区分订单笔数和运单件数，发货后按订单关联。

## 0.8.6 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/894a378a472b59f8a8503cea84600e9d271cd515)

- 菜鸟和淘宝区分[本账号、关联号码和待确认](docs/dashboard.md#账号筛选与包裹归属)。单账号统计按本账号计算，全部账号按运单去重。收件标记仅在本轮同步中比对。

## 0.8.5 · 2026-12-13　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/aeb69254cb946792bed897969536a53107f378d6)

- 登录时推荐 Cookie，扫码失败后可以切换方式。打开菜鸟或淘宝详情时复核取件状态。
- 可选[快递100或快递鸟补查](docs/dashboard.md#第三方物流查询)，默认关闭。开启自动补查后全局每 15 分钟最多查询一件，跳过隐藏件及无运单号订单。

## 0.8.4 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/56a3c40e07844679b62c5d43d2c7a75b57ac780e)

- 支持为各拼多多账号[指定菜鸟或淘宝账号补查物流](docs/dashboard.md#拼多多用菜鸟补查物流)。可按需或分批查询，标明来源，保留原账号归属、取件码和件数。

## 0.8.3 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/835a49c3c8a96684ef66f8b552280b0b6535cbb1)

- 首页支持按账号昵称或编号切换。单列菜鸟和淘宝待发货订单，发货后关联去重。管理员可隐藏订单及其后续运单，也可以恢复。

## 0.8.2 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/7ec10a28760832a08767882534802e62f84e4b24)

- 修复部分自提点凭取货码签收后仍计入待取的问题。驿站代签和请凭码领取的通知保留待取状态。

## 0.8.1 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/311973cb7914fb647cc911ab6daf4e5efb7ceb1d)

- 在弹窗中查看和补查物流，切换账号后隔离返回结果。管理员可[隐藏单件、批量清理异常件和恢复](docs/dashboard.md#物流弹窗与隐藏包裹)。隐藏只影响卡片。

## 0.8.0 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/51a8bb0f03d763998122c471fb33d17ee5cb2e33)

- 支持[刷新当前或全部账号](docs/dashboard.md#手动刷新快递)、[仅数量卡片](docs/dashboard.md#仅数量模式)和[待取数量提醒蓝图](docs/automation.md#按待取数量提醒)。
- 改进会话续期和卸载清理，减少诊断中的个人信息。增加反馈表单、版本检查及可复现的安装包。

</details>

<details>
<summary>0.7.8 至 0.6.0　·　首次发布、多账号与登录</summary>

## 0.7.8 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/8dda324d246349d5544dc8b027c2175292378670)

- 淘宝和菜鸟换码时拦截重复二维码，显示本次窗口获取的新码数量。

## 0.7.7 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/31d60ee591ffa1fb2305d223cd1f8e24a9088114)

- 修复已取件仍计入待取的问题，避免较早的驿站记录覆盖已取件轨迹。

## 0.7.6 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/f90dbf51a6138c3c223a38a83dba3e135d02a58f)

- 修复多账号筛选混入其他账号包裹的问题，支持比较同一平台独有和重叠的运单。

## 0.7.5 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/3e2b69da82b8ea5643030724fd06dea3047f9be1)

- 显示淘宝二维码前核验状态，细分扫码错误，并补充小米快递 4001 提示。

## 0.7.4 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/dd6cba95ffa8fe7cb061da45c3420e1adb6dc7e6)

- 隔离小米登录会话，修复授权失败后复用旧二维码和导入误判。

## 0.7.3 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/a69eaebf904b90771d60a9fcefa73e4c7fe9de3b)

- 处理菜鸟只更新部分令牌的情况，区分扫码后的令牌错误与会话失效。

## 0.7.2 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/96897433b3a94c3d425b34c0928cad408440b46e)

- 修复分行 Cookie 和 cURL 导入，分别提示京东和拼多多的登录问题。

## 0.7.1 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/1f14fcc4ded3c4c01751b4fbce23ea662bd23c5a)

- 隔离菜鸟和淘宝登录会话，支持更换二维码并区分扫码后的校验错误。

## 0.7.0 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/54f58415fb402ae6670398d6a594a8444e9b81de)

- 增加概览卡片、物流弹窗、手动同步和账号数据完整性提示。

## 0.6.0 · 2026-12-12　[提交](https://github.com/bilezhou/homeassistant-guotrace/commit/3b21ddb9018c1f8bf8ca1ffac05df5e41f2e73fe)

- 首次公开发布。支持多平台、多账号同步包裹，卡片可以独立设置筛选条件。

</details>

## 文档与维护

| 日期 | 内容 |
| --- | --- |
| 2026-12-13 | 精简首页，分开安装、使用和常见问题，补充每人一张取件卡的设置步骤。按版本整理更新日志，打包时检查当期记录。 |
| 2026-12-13 | [添加自愿支持入口](https://github.com/bilezhou/homeassistant-guotrace/commit/12622c3) |
| 2026-12-12 | [增加 HACS 与集成按钮、单列卡片预览](https://github.com/bilezhou/homeassistant-guotrace/commit/91d7903) |
| 2026-12-12 | [补充侧边栏恢复、手动添加卡片与资源排查](https://github.com/bilezhou/homeassistant-guotrace/commit/107c02a) |
