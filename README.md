# DeepSeek Balance

**简体中文** | [English](README.en.md)

一款极简、轻量、支持双主题切换的 DeepSeek API 余额桌面查询软件。打开即查，无后台驻留，专注清晰呈现可用总余额、充值余额与赠金余额构成。

## 宣传片与使用演示

40 秒快速了解 DeepSeek Balance 的真实界面、双主题切换与 DPAPI 本机加密存储：

https://github.com/user-attachments/assets/8d17ce41-ca0f-4537-ab8d-54a6ebc6f3e3

## 下载安装（推荐，免配置 Python）

前往 [GitHub Releases](https://github.com/Amati1as/deepseek-balance/releases/latest) 下载最新 Windows 桌面端程序：

- **Windows 安装版（推荐）**：下载 `DeepSeekBalance-Setup-v2.1.0.exe`，双击按向导安装即可，自动生成桌面与开始菜单快捷方式，并支持在系统「应用和功能」中一键卸载。
- **Windows 绿色便携版**：下载 `DeepSeekBalance-Portable-v2.1.0-win64.zip`，解压后直接双击 `DeepSeekBalance.exe` 运行。

> 普通用户下载安装包后**无需安装 Python 或任何依赖**，首次打开直接输入自己的 DeepSeek API Key 即可使用。

## 特性

- **极简高对比度双主题设计**：内置深邃黑与浅灰白两套全量通过 WCAG AA 对比度校验的主题，Windows 11/10 原生标题栏自动融合画布底色，支持一键切换并记住偏好。
- **中英双语与币种联动**：支持通过顶栏 `中 | EN` 分段开关、币种胶囊（`CNY ⇄` / `USD ⇄`）、设置弹窗或快捷键 `Ctrl + L` 一键切换中文版（人民币 `¥`）与英文版（美元 `$`）；单一币种账户自动按实时参考汇率换算展示。
- **一体化余额仪表卡片**：大字号分层显示可用总余额（支持点击一键复制）、4× 超采样抗锯齿无接缝构成比例条与充值/赠金占比明细。
- **完备桌面端体验**：支持单实例唤醒（重复点击图标自动聚焦已打开窗口）、任务栏独立应用图标、Windows 安装向导与标准卸载支持。
- **纯标准库网络与加密**：网络请求与汇率获取均采用 Python 标准库 `urllib` + 系统证书校验；界面矢量图标基于 Pillow 4× 超采样抗锯齿绘制，高分屏下依然锐利。
- **隐私与本机安全存储**：**本软件及仓库不包含任何预设 API Key**。首次启动自动弹出配置窗口，密钥仅保存在当前用户主目录下，Windows 平台默认使用系统 **DPAPI** 本机加密存储。

## 隐私与安全说明

- 仓库与发行版安装包中**不含任何真实 API Key** 或个人配置文件，用户初始密钥均为空。
- 您的 API Key 仅会保存在 `~/.deepseek_balance_config.json`（即用户个人目录，不会写入软件安装目录或代码仓库）：
  - **Windows**：勾选「记住 API Key」后，使用 `CryptProtectData`（Windows DPAPI）以当前 Windows 账户凭据加密保存（字段为 `api_key_dpapi`），明文密钥不会落盘。
  - **macOS / Linux**：保存于用户主目录并自动将文件权限设为 `0600`。
  - 如取消勾选「记住 API Key」，仅在当次运行内存中使用，不会将密钥写入磁盘。
- 界面底部仅展示脱敏后的密钥尾号（如 `sk-•••3a9f`），不会暴露完整密钥。

## 快捷键

| 快捷键 | 功能 |
| --- | --- |
| `F5` / `Ctrl + R` | 刷新余额 |
| `Ctrl + L` | 切换中英文与币种（中文 ¥ / EN $） |
| `Ctrl + ,` | 打开 API Key 与语言设置 |
| `Enter` / `Esc` | 设置窗口中保存 / 取消 |

## 从源码运行与本地打包（开发者）

### 1. 环境准备

需要 **Python 3.10+**，安装依赖：

```bash
pip install -r requirements.txt
```

### 2. 运行程序

无控制台窗口启动：

```bash
pythonw deepseek_balance.pyw
```

或通过模块方式启动：

```bash
python -m pip install -e .
python -m deepseek_balance
```

### 3. 本地打包 Windows 桌面软件 / 安装包

安装 PyInstaller 后运行一键打包脚本（如本机已安装 Inno Setup 6，会同时生成 `Setup.exe` 与便携版 `.zip`）：

```powershell
pip install pyinstaller
.\packaging\build_windows.ps1 -Version 2.1.0
```

## 项目结构

```text
.
├── .github/workflows/
│   └── release.yml             # 自动测试、构建安装包并发布 GitHub Release
├── assets/                     # 应用图标与品牌 Logo
│   ├── deepseek_balance.ico
│   └── logo.png
├── packaging/                  # Windows 桌面端打包与安装向导配置
│   ├── build_windows.ps1
│   ├── deepseek_balance.spec
│   ├── installer.iss
│   ├── launcher.py
│   └── version_info.txt
├── scripts/
│   └── setup_shortcut.py       # 开发环境桌面快捷方式生成脚本
├── src/deepseek_balance/
│   ├── __init__.py
│   ├── __main__.py             # 模块与桌面端启动入口（含单实例检测）
│   ├── api.py                  # DeepSeek 余额与参考汇率接口客户端
│   ├── config.py               # 用户目录配置与 Windows DPAPI 加密
│   ├── i18n.py                 # 中英双语文案与语言-币种映射
│   ├── icons.py                # 4× 超采样抗锯齿图标与比例条绘制
│   ├── runtime.py              # 打包资源路径、AppID 与单实例互斥锁
│   ├── theme.py                # 双主题设计 Token 与 DWM 标题栏适配
│   └── ui.py                   # 主窗口与设置弹窗
├── tests/
│   └── test_core.py            # 核心解析、安全存储与运行时单元测试
├── deepseek_balance.pyw        # 无控制台启动入口
├── pyproject.toml
├── README.md                   # 中文说明文档
├── README.en.md                # 英文说明文档
├── requirements.txt
└── LICENSE
```

## 开源协议

基于 [MIT License](LICENSE) 开源。
