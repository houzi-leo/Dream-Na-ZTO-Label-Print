# Dream-Na ZTO Label Print

> 品牌 **Dream-Na** ｜ 作者 **Houzileo** ｜ 出品 **夕月文化工作室**

一个面向快递面单处理场景的 Android 工具：从订单文本识别收寄信息，核对 12 项字段，套用快递模板，通过蓝牙打印机输出面单。核心逻辑运行在本机，OCR 链路可选云端接口。

> **兼容性**：仅测试用于 **得力 382W 蓝牙版**打印机有效，其他打印机型号未验证。TSPL 指令在其他机型上的表现需要自行测试。

> 本项目为个人工具开源版本。所有示例数据均为虚构占位，不含任何真实姓名、手机号或地址。

[English README](README_EN.md)

## 功能

- **订单识别**：粘贴订单文本或截图 OCR，自动回填 12 项字段（运单号、三段码、集包地、收/寄件人姓名/电话/地址、寄件码、物品、日期）。
- **字段核对**：单页两栏网格展示全部字段，改动实时同步到面单预览与打印指令。
- **快递模板**：内置中通 TSPL 模板（真机打纸验证），运单号、三段码、集包地等 12 项字段一次核对。
- **面单预览**：浏览器内实时渲染面单（JsBarcode 生成条码），带实物比例预览。
- **蓝牙打印**：连接蓝牙打印机直接输出 TSPL 指令；支持打印测试页。
- **TSPL 导出**：生成可复制的 TSPL 指令文本，便于适配其他打印通道。

## 技术栈

| 层 | 技术 |
|---|---|
| 宿主 | Android（minSdk 29 / targetSdk 34，arm64-v8a） |
| UI | HTML + CSS + 原生 JS，运行在 WebView |
| OCR | RapidOCR（端侧，模型内置） |
| 条码 | JsBarcode.all.min.js（本地，无网络请求） |
| 打印 | 蓝牙 SPP → TSPL 指令 |
| 构建 | Gradle 8.9 + JDK 17 |

## 目录结构

```
.
├── app/                       Android 主工程（WebView 宿主 + 前端资源）
├── tools/
│   ├── BluetoothProbe/        蓝牙 TSPL 调试工具（独立小工程）
│   ├── 面单TSPL渲染器.py       TSPL → PNG 校验渲染器
│   └── 打印校准表.json         字段坐标校准数据
├── verify/                    TSPL / 模板 / 布局门禁脚本
├── docs/                      功能说明、模板规格、构建指南、打印差异归因
└── screenshots/               UI 截图（无真实数据）
```

## 构建

见 [docs/构建指南.md](docs/构建指南.md)。需要 JDK 17、Gradle 8.9、Android SDK 34。

```bash
cd 项目根目录
bash build.sh                # 默认 assembleDebug
```

release 签名密钥不随仓库分发；如需发布包，自行生成 keystore 并按 `app/build.gradle` 里的注释启用签名配置。

## 安装包

编译好的安装包放在本仓库的 [Releases 页面](https://github.com/houzi-leo/Dream-Na-ZTO-Label-Print/releases)（当前版本 v1.2.1）。安装需开启系统的「未知来源应用」开关。这是自签名包，不依赖任何应用市场。

## 隐私与数据

见 [SECURITY.md](SECURITY.md)。仓库内所有文本、代码、截图均使用虚构占位数据；不收集、不上传用户面单数据（除非用户主动配置云端 OCR 接口）。

## 门禁

改 TSPL 模板或字段坐标后，跑以下脚本确认无回归：

```bash
python3 verify/lint_multi.py --courier all
python3 "verify/lint_t spl.py"
python3 verify/verify_template_source.py
python3 verify/verify_template_switch.py
python3 verify/verify_layout.py --courier all
```

## 支持项目

如果这个项目帮你省了时间，欢迎去 GitHub 点一颗 **Star** —— 这是对 Dream-Na 最大的支持，也帮助更多人发现它。应用首次启动也会友好地提醒一次。

## License

MIT — 见 [LICENSE](LICENSE)。
