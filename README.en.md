# DeepSeek Balance

[简体中文](README.md) | **English**

A minimalist, lightweight desktop app with dual themes for checking your DeepSeek API account balance. Open to check immediately—no background daemon—presenting your available total balance alongside topped-up and granted credit breakdowns.

## Demo Video

Watch this 40-second retro pixel promo to see the real UI, dual themes, currency switching, and local DPAPI encryption in action:

https://github.com/user-attachments/assets/8d17ce41-ca0f-4537-ab8d-54a6ebc6f3e3

## Download & Install (Recommended, No Python Required)

Go to [GitHub Releases](https://github.com/Amati1as/deepseek-balance/releases/latest) to download the latest Windows desktop release:

- **Windows Installer (Recommended)**: Download `DeepSeekBalance-Setup-v2.1.0.exe` and follow the setup wizard. It creates Desktop and Start Menu shortcuts automatically and supports standard uninstallation via Windows *Apps & Features*.
- **Windows Portable Edition**: Download `DeepSeekBalance-Portable-v2.1.0-win64.zip`, extract it, and double-click `DeepSeekBalance.exe` directly.

> End users do **not** need Python or any dependencies installed. Just launch the app and enter your own DeepSeek API key on first run.

## Features

- **High-Contrast Dual-Theme UI**: Built-in Dark and Light themes meeting WCAG AA contrast across every surface, with seamless Windows 11/10 native title bar integration and persistent preferences.
- **Bilingual UI & Currency Coupling**: Toggle instantaneously between **Chinese (`CNY ¥`)** and **English (`USD $`)** via the header `中 | EN` switcher, clickable currency pill (`CNY ⇄` / `USD ⇄`), Settings dialog, or `Ctrl + L`. Single-currency accounts automatically convert via live reference FX rates with clear attribution.
- **Unified Balance Instrument Card**: Clear total balance typography (click to copy), 4× supersampled segmented proportion bar, and integrated topped-up vs. granted breakdown with percentages.
- **Complete Desktop Experience**: Single-instance window activation (re-launching focuses the existing window), dedicated taskbar app icon, Windows setup wizard, and standard uninstaller.
- **Standard-Library Networking & Crisp Vector Icons**: Uses Python's standard `urllib` with system TLS verification for balance & FX queries, plus 4× supersampled anti-aliased icons via Pillow for HiDPI sharpness.
- **Privacy & Local Encrypted Storage**: **No API key is bundled in this repository or installer.** On first launch, a settings dialog prompts for your key, which is stored only in your user home directory—encrypted via Windows **DPAPI** by default.

## Privacy & Security

- Neither the source repository nor the release installers contain any pre-configured API key; every new installation starts with an empty key.
- Your API key is saved only under `~/.deepseek_balance_config.json` (in your personal home directory, never inside the application install directory or repository):
  - **Windows**: When *Remember API Key* is checked, the key is encrypted with `CryptProtectData` (Windows DPAPI) tied to your Windows user account (`api_key_dpapi`), so plaintext keys never touch disk.
  - **macOS / Linux**: Saved in your home directory with file permissions automatically restricted to `0600`.
  - If *Remember API Key* is unchecked, the key stays in memory only for the current session.
- Only a masked suffix (such as `sk-•••3a9f`) is shown in the footer; the full key is never displayed on the main screen.

## Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `F5` / `Ctrl + R` | Refresh balance |
| `Ctrl + L` | Toggle language & currency (ZH ¥ / EN $) |
| `Ctrl + ,` | Open API Key & preferences |
| `Enter` / `Esc` | Save / Cancel in settings dialog |

## Run from Source & Local Packaging (Developers)

### 1. Prerequisites

Requires **Python 3.10+**. Install dependencies:

```bash
pip install -r requirements.txt
```

### 2. Run

Launch without a console window:

```bash
pythonw deepseek_balance.pyw
```

Or install as a package and run as a module:

```bash
python -m pip install -e .
python -m deepseek_balance
```

### 3. Build Windows Desktop Executable & Installer Locally

Install PyInstaller and run the build script (if Inno Setup 6 is installed locally, both `Setup.exe` and the portable `.zip` will be generated):

```powershell
pip install pyinstaller
.\packaging\build_windows.ps1 -Version 2.1.0
```

## Project Structure

```text
.
├── .github/workflows/
│   └── release.yml             # CI test, Windows packaging, and GitHub Release publishing
├── assets/                     # App icon and brand logo
│   ├── deepseek_balance.ico
│   └── logo.png
├── packaging/                  # PyInstaller & Inno Setup packaging scripts
│   ├── build_windows.ps1
│   ├── deepseek_balance.spec
│   ├── installer.iss
│   ├── launcher.py
│   └── version_info.txt
├── scripts/
│   └── setup_shortcut.py       # Dev helper to create a Windows Desktop shortcut
├── src/deepseek_balance/
│   ├── __init__.py
│   ├── __main__.py             # Package & desktop entry point (with single-instance guard)
│   ├── api.py                  # DeepSeek balance & FX rate API client
│   ├── config.py               # Home-directory config & Windows DPAPI encryption
│   ├── i18n.py                 # Bilingual strings & language-currency mapping
│   ├── icons.py                # 4× supersampled anti-aliased icons & ratio bar
│   ├── runtime.py              # Frozen asset path, AppID, and single-instance mutex
│   ├── theme.py                # Dual-theme design tokens & DWM titlebar integration
│   └── ui.py                   # Main window and settings dialog
├── tests/
│   └── test_core.py            # Unit tests for API parsing, config security, and runtime
├── deepseek_balance.pyw        # Console-free Windows launcher
├── pyproject.toml
├── README.md                   # Chinese documentation
├── README.en.md                # English documentation
├── requirements.txt
└── LICENSE
```

## License

Licensed under the [MIT License](LICENSE).
