# 参与裹迹开发

[问题反馈](https://github.com/bilezhou/homeassistant-guotrace/issues/new/choose) · [安全反馈](SECURITY.md) · [更新记录](CHANGELOG.md)

## 已冻结的用户操作和实体格式

未经维护者明确确认，请保留下列行为。上游网页迁移时同步修正链接、教程和测试，不要隐藏入口。

- 选择平台后当页展示对应官网和获取步骤。添加、重新配置、失效重登、报错重试均可见。Cookie 优先，扫码自选，丰巢直接短信。
- 保留原账号和实体 ID。侧边栏、手动加卡、单账号筛选、自动化入口见[安装说明](docs/start.md)。
- [明细格式](docs/entities.md)保持向后兼容。实体值按账号和状态计数。隐藏件不写明细，禁止把凭据或私人备注放入属性。调整格式时保留旧字段并走版本迁移。
- 使用虚构数据运行 `pytest -q` 和 `python -m scripts.check_ha`。登录首屏、跨账号隔离、待发货与大列表用例必须通过。

## 先复现，再修改

用虚构账号和运单描述复现步骤。报告数量差异时区分单个账号、全部账号和卡片筛选。若是状态判断问题，请用最少的虚构事件写出先后顺序与预期结果。原始登录请求、平台响应和真实包裹详情不能放入仓库。

| 想改的内容 | 代码位置 | 建议验证 |
| --- | --- | --- |
| 新平台、登录入口 | `config_flow.py`、`providers.py`、`translations/` | 换账号、取消登录、失效后重新认证 |
| 状态、物流轨迹 | `api.py`、`models.py` | 逆序轨迹、已取件、缺少时间与图片 |
| 后台同步与统计 | `coordinator.py`、`websocket.py`、`diagnostics.py` | 自动续期、旧数据、跨账号去重与隐私 |
| 卡片 | `frontend/guotrace-card.js` | 手机、宽屏、明暗主题、切换账号时的慢响应 |
| 自动化 | `blueprints/automation/guotrace/` | 默认通知、手机通知、离线恢复 |

集成源码都位于 `custom_components/guotrace/`。新增模块和资源时，请同时更新 `scripts/build_release.py` 的打包清单。

## 版本与安装包

从 0.11.0 起，以本仓库为唯一维护源。集成、前端卡片和蓝图一起验证，家庭环境与公开安装使用同一构建产物。按账号的设置保存在 HA 中，勿写进代码或打包目录。发布前核对版本号、资源地址、更新日志和安装包的 SHA-256。

## 在本地运行

使用 Python 3.12 或 3.14 和 Node.js 22 或 24。在仓库根目录创建并激活虚拟环境。Windows PowerShell 用 `.venv\Scripts\Activate.ps1`，Linux 或 macOS 用 `source .venv/bin/activate`。

```sh
python -m venv .venv
# 激活环境后执行
python -m pip install -e ".[test]"
python -m compileall -q custom_components scripts
python -m ruff check --select E9,F63,F7,F82 custom_components scripts tests
python -m pytest -q
node --test tests/test_card_accounts.cjs
python scripts/build_release.py
```

测试只需要虚构数据。检查真实 HA 模块导入和蓝图语法时，请在**单独的 Python 3.14 虚拟环境**中运行以下命令。脚本使用临时配置目录，无需连接家里的 HA。

```sh
python -m pip install "homeassistant==2026.2.3" home-assistant-frontend
python -m scripts.check_ha
```

## 提交与发布

GitHub 的文件列表显示最近一次提交的标题。按用途拆分提交，标题用简短的用途说明，例如「快递同步与仪表盘卡片」或「安装与账号配置指南」。技术原因和验证结果写入提交正文。

每次发布在[更新日志](CHANGELOG.md)顶部单独加一节，标题格式为 `## X.Y.Z · YYYY-MM-DD`。用以 `- ` 开头的列表写清新增能力、修复的问题或需要用户操作的步骤。只调整文档时，记在「文档与维护」即可。首页保留当前用法和日志入口。

1. 关联 Issue，描述预期行为、变更范围、测试结果和仍未覆盖的情况。保持旧卡片配置可用。
2. 版本变更需同步 `manifest.json`、`const.py`、`pyproject.toml`、卡片版本、首页和[卡片资源地址](docs/dashboard.md#卡片加载失败)，补充 [CHANGELOG.md](CHANGELOG.md)。
3. 构建脚本在 `dist/` 生成包含集成、蓝图、许可证及来源声明的 ZIP 和 SHA-256 文件。只将 `custom_components/guotrace/` 复制到 HA 对应目录。蓝图按需[单独导入](docs/automation.md)。
4. 用隔离的测试实例验证安装、从旧版升级、重新认证和卸载。发布前请确认变更遵守 [GPL-3.0-only](LICENSE)，保留[项目来源](NOTICE.md)。

## 发布说明和论坛排版

GitHub 首页依次介绍功能、安装、使用和常见问题。首页只放常用入口，逐步操作、示例和排查放在 docs。新功能说明写明入口、默认行为、适用权限、验证方法和限制。涉及反馈时注明可选内容与隐私范围。

论坛主帖保留示例图，依次介绍功能、安装与升级、常用场景、问题反馈、来源与支持。版本记录集中放在帖子最下方，按新到旧排列，最后一行链接到 CHANGELOG.md。发布前核对实际版本、图文和链接，确保示例不含个人资料。

## 设计与维护参考

- [Home Assistant 配置选项](https://contributors.home-assistant.io/core/integrations/options-flow/)与[诊断数据规范](https://contributors.home-assistant.io/core/quality-scale/diagnostics/)用于核对配置重载和隐私处理。
- [HACS 集成目录要求](https://www.hacs.xyz/docs/publish/integration/)与[蓝图结构](https://www.home-assistant.io/docs/blueprint/schema/)用于核对安装路径及自动化配置。
- 维护方式可参考 [integration_blueprint](https://github.com/ludeeus/integration_blueprint) 和 [SonoffLAN](https://github.com/AlexxIT/SonoffLAN)。裹迹的代码来源及二次开发说明见 [NOTICE.md](NOTICE.md)。
