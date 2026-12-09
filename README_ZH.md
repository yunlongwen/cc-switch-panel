# CC Switch Panel

[English](README.md) | 简体中文

自托管的 cc-switch 配置管理 Web 面板。Codex 拥有专属模型工作空间、MCP 编辑器和 Skills 管理页面，沿用既有配置数据库。其他 Agent 继续使用已有的 CLI 工作流。

> **版本：** 0.1.0（源码预发布） · **许可：** MIT — 见 [LICENSE](LICENSE)。本项目基于 [CC Switch](https://github.com/farion1231/cc-switch)（MIT）构建；第三方组件遵循各自许可，见[第三方声明](THIRD_PARTY_NOTICES.md)。

## 功能特性

- 模型目录与连接详情，侧边抽屉提供模型、连接/认证与变更预览。
- "仅保存"与"保存并应用"两种流程，带版本冲突检查；支持文件回读的场景会核对落盘结果，失败时给出明确的分步反馈。
- 上游模型发现失败时仍可手动填写模型 ID；发现流程绝不伪造模型列表。
- 新建 Codex 连接时可拉取真实模型 ID，并在保存前对选定模型做一次真实请求校验（取决于后端能力声明）。
- 配置诊断会比对已保存值与服务器上的 Codex 配置文件；不会检查也不宣称校验正在运行的 Codex 会话。
- 供应商、资源与 Agent 工作流由 cc-switch CLI 支撑，能力以已安装 CLI 的实际功能为边界。
- Codex 的 MCP 编辑器会遮盖凭据，按服务同步并核对配置文件。Skills 页面分别显示安装、Codex 启用和文件状态，按已安装 CLI 提供的能力开放操作。详见[工具清单](docs/CODEX_TOOLS.md)。
- 在「工具与扩展 → Skills 技能」中搜索 skills.sh 公共市场，查看来源仓库，并直接选择结果安装到 Codex。
- 高级工作台按已安装的 cc-switch CLI 生成命令分组；Skills 命令会标明只读、仅 Codex 或共享范围，校验失败时保留输入；写命令超时后会保持锁定，直到只读状态核对成功。
- 前端自包含构建，不依赖任何外部 CSS / JavaScript CDN。
- 智谱（BigModel）Responses 兼容：成功响应携带 `"error": null` 字段、`/models` 目录使用 `slug` 字段、失败时原样透传上游错误内容。
- 可将连接"同步模型"得到的目录推入 Codex 的 `/model` 选择列表（`models.json`），并按连接记录归属；删除连接时自动清理其独占的条目，共享条目保留。
- cc-switch 的交互式确认（如供应商删除）在伪终端下自动应答，无头部署也能安全执行。

当前限制：进程内协调、单 worker 部署、无多用户授权模型、不提供任意 shell、各 Agent 功能支持程度不同。详见[路线图](docs/ROADMAP.md)与[架构说明](docs/ARCHITECTURE.md)。

## 快速开始

使用源码包时，请先解压 `cc-switch-panel-source.tar.gz`，进入解压后的 `cc-switch-panel/` 目录再运行以下命令。

环境要求：Python 3.11+、Node.js 22+，以及一个已有用户数据库的可用 cc-switch CLI。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
make check
```

为拥有既有 cc-switch 数据库与 Codex 配置的账号配置进程环境，然后启动单 worker 开发服务器：

```bash
export CC_SWITCH_BIN="$(command -v cc-switch)"
export CC_SWITCH_DB="$HOME/.cc-switch/cc-switch.db"
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export CC_SWITCH_CODEX_CONFIG="$CODEX_HOME/config.toml"
make build
python -m uvicorn app:app --host 127.0.0.1 --port 9820 --workers 1
```

打开 `http://127.0.0.1:9820/`。应用假定数据库已存在，不会初始化 cc-switch 的数据库，也不会在启动时配置凭据或写入任何用户/供应商密钥。**不要把开发服务器暴露给不可信网络**；正式部署请参考[部署指南](docs/DEPLOYMENT.md)，并为所有路由配置带认证的反向代理。

将 `.env.example` 复制到源码目录之外的私有文件，按服务账号定制。环境文件可能包含敏感路径，**严禁提交入库**。供应商 API Key 请存放在 cc-switch 中，而不是面板的环境变量里。

## 开发

`make check` 会构建自包含页面、使用临时数据库与隔离 CLI 主目录运行后端测试、运行前端事件测试、检查 JavaScript 语法并编译 Python 模块。CI 在 Python 3.11–3.13 与 Node 22 上执行同样的检查。

```bash
make build       # 重新生成 index.html 与 runtime-build.json
make test        # Python 与 Node 测试套件
make check       # 构建 + 测试 + 语法检查
make doctor      # 只读的本地环境与数据文件诊断
make source      # 许可门控的白名单源码归档
```

可用 `make PYTHON=/path/to/python NODE=/path/to/node check` 覆盖可执行文件路径。参见[贡献指南](CONTRIBUTING.md)、[配置说明](docs/CONFIGURATION.md)与[架构说明](docs/ARCHITECTURE.md)。

测试必须使用临时数据库和独立的 CLI 主目录；绝不允许为演示行为而修改运维者的真实模型/供应商配置。单元测试通过并不代表已部署服务加载了最新后端代码；本地源码改动也不代表生产服务已重启并在真实浏览器中完成验证。

## 配置与数据安全

面板读取 cc-switch 的既有数据库。编辑受支持的记录前，会在源码目录之外创建 SQLite 备份。备份目录必须属于服务账号且仅其可访问（`0700`），备份文件权限为 `0600`。权限过宽的既有目录会被原样保留并拒绝使用；含符号链接的路径、位于不可信账号可写父目录下的路径同样会被拒绝；粘滞位父目录仅在属于 root 或服务账号时被接受。备份可能包含凭据，必须与数据库同级保护。此前部署位置中的既有备份不会被移动；参见[配置与迁移](docs/CONFIGURATION.md)。

编辑 Codex 配置时，请让面板与 cc-switch CLI 使用同一服务账号和 `CODEX_HOME`；只设置面板侧文件路径不会改变 CLI 的环境。服务请绑定回环地址并置于认证之后。报告漏洞前请先阅读[安全策略](SECURITY.md)。

## 项目文档

- [配置说明](docs/CONFIGURATION.md)（英文）
- [部署指南](docs/DEPLOYMENT.md)（英文）
- [架构与支持边界](docs/ARCHITECTURE.md)（英文）
- [路线图](docs/ROADMAP.md)（英文）
- [发布清单](docs/RELEASING.md)（英文）
- [变更日志](CHANGELOG.md)
- [第三方声明](THIRD_PARTY_NOTICES.md)
- [安全策略](SECURITY.md)（英文）

## 贡献与许可

贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。项目处于预发布阶段，以 MIT 许可发布；再分发须保留许可与第三方声明。
