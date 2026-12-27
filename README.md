# Terrafirma 简体中文汉化工程 (Terrafirma-ZH-CN)

[![tModLoader](https://img.shields.io/badge/tModLoader-1.4.4-2ea44f)](https://store.steampowered.com/app/1281930/tModLoader/)
[![Language](https://img.shields.io/badge/Localization-zh--Hans-blue)](#)
[![Validation](https://img.shields.io/badge/HJSON_Validator-100%25_Pass-brightgreen)](#)

本项目为《泰拉瑞亚》(Terraria / **tModLoader 1.4.4**) 优质开源内容与战斗大修模组 **[Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma)** 提供完整的**简体中文（`zh-Hans`）**本地化支持，并附带全自动化的候选发现、HJSON 语法/标签严格校验与双形态合规打包工程脚本。

---

## 一、原 Mod 信息与适配版本

| 项目 | 详情 |
| :--- | :--- |
| **原 Mod 名称** | **Terrafirma**（内部名称：`Terrafirma`） |
| **原 Mod 开源仓库** | [https://github.com/The-Terrafirma-Team/Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma) |
| **原作者** | `JonaBlackstar, Fred` |
| **适配平台版本** | **tModLoader 1.4.4** |
| **适配原 Mod 版本** | `v0.1`（原模组前置依赖：`Daybreak`） |
| **汉化覆盖率** | **100%**（共 `171` 条叶子词条：`140` 条有效文本逐条精翻 + `31` 条空占位保留） |

### 汉化模块覆盖
- **按键与技能系统**（`Keybinds` / `Skills`）：格挡键、技能槽、技能书、净化 / 聚气一击 / 震地猛击等多行动态数值描述
- **物品、武器与配饰**（`Items`）：骑枪、盾牌、修补工具包、秘法沙漏、弹簧靴、八音盒、盆栽腐化/猩红植物、魔矿水晶等 74 条词条
- **增益与减益状态**（`Buffs`）：篝火/红心灯笼/星星瓶/巴斯特雕像/向日葵强化增益，破防、眩晕、禁飞、净化、冰冻等状态
- **原版套装与物品重做**（`VanillaSetBonus` / `VanillaItemTooltips`）：铅、银、钨、金套装重做多行奖励与十字章护身符等调整提示
- **配置菜单与词缀**（`Configs` / `Prefixes` / `EnemyPrefix`）：客户端/服务端配置开关、战斗大修开关、玩家气势词缀与敌怪精英词缀

---

## 二、安装与使用教程

### 方式一：作为独立外挂汉化 Mod 安装（推荐玩家使用）

1. **下载汉化包**：前往本仓库 [Releases](../../releases) 页面下载 `TerrafirmaChinese-v1.0.0.zip`（或直接复制仓库中的 `dist/TerrafirmaChinese` 文件夹）。
2. **放入本地源码目录**：解压并将 `TerrafirmaChinese` 文件夹放置到 tModLoader 的 `ModSources` 目录：
   ```text
   %USERPROFILE%\Documents\My Games\Terraria\tModLoader\ModSources\TerrafirmaChinese\
   ```
3. **游戏内一键编译启用**：
   - 启动 **tModLoader (1.4.4)**，确保已安装原模组 **Terrafirma**（及其前置 `Daybreak`）；
   - 在主菜单点击 **创意工坊 (Workshop)** → **开发模组 (Develop Mods)**；
   - 找到 **Terrafirma 简体中文汉化 (`TerrafirmaChinese`)**，点击 **生成 + 重新加载 (Build + Reload)**；
   - 游戏语言切换为「简体中文」即可直接体验完整汉化。

### 方式二：向上游原仓库贡献 Pull Request

1. Fork 原仓库 [The-Terrafirma-Team/Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma)；
2. 将 `dist/Terrafirma_PR_Files/Localization/zh-Hans.hjson`（或 Release 中的 `Terrafirma_PR_Files-v1.0.0.zip` 解压文件）放入原仓库 `Localization/` 目录；
3. 提交 Commit 并发起 Pull Request。

---

## 三、工程结构与本地复现校验

```text
.
├── src/
│   ├── discover.py          # GitHub 1.4.4 候选 Mod 自动发现与硬性过滤拉取脚本
│   ├── validator.py         # HJSON 语法、UTF-8 无 BOM、Key 树与泰拉瑞亚标签严格校验器
│   └── packager.py          # 双形态合规打包、版权安全审计与交付报告生成器
├── tests/
│   └── test_validator.py    # 校验器 19 项 pytest 单元测试
├── workspace/
│   └── candidates/          # 自动筛选的 Top 5 候选 Mod 清单 (shortlist.md)
└── dist/
    ├── Terrafirma_PR_Files/ # 【形态 A】上游 PR 纯净本地化文件包
    ├── TerrafirmaChinese/   # 【形态 B】独立外挂汉化 Mod 源码骨架
    └── DELIVERY_REPORT.md   # 详细词条统计、术语表与发布报告
```

本地运行单元测试与校验：
```bash
pytest -v tests/test_validator.py
python src/validator.py
python src/packager.py
```

---

## 四、AI Assisted 汉化说明

- 本项目的仓库检索筛选、校验工具链开发与中文本地化翻译由 **Antigravity Agent** 辅助完成（**AI Assisted Localization**）。
- 所有词条均严格对齐《泰拉瑞亚》1.4.4 官方简体中文术语体系（如 `Melee`→近战、`Life Regen`→生命再生、`Mana`→魔力、`Buff/Debuff`→增益/减益、`Reforge`→重铸、`Music Box`→八音盒、`Demonite/Crimtane`→魔矿/猩红矿等）。
- 全部译文均已通过 `src/validator.py` 本地自动化校验：**UTF-8 无 BOM 编码、HJSON 语法、171 条嵌套 Key 树 100% 对齐、`{0}`/`{1}` 动态占位符一致性及 `'''...'''` 多行文本块结构零报错通过**。如发现个别语境有更佳译法，欢迎提交 Issue 或 PR 改进！

---

## 五、版权与免责声明（Disclaimer）

1. **纯净本地化合规声明**：本仓库及发布的 Release 压缩包**仅包含**独立翻译的简体中文 `.hjson` 文本、最简空壳 `Mod` 加载类及自动化 Python 工具脚本；通过 `.gitignore` 与打包审计机制严格隔离，**绝不包含任何原模组《Terrafirma》的美术贴图、音频资源、编译二进制文件（`.tmod`/`.dll`）或原 C# 游戏逻辑源码**。
2. **知识产权归属**：原模组《Terrafirma》的名称、设定及原始代码一切权利均归原作者 **JonaBlackstar, Fred (The Terrafirma Team)** 所有（原仓库：[The-Terrafirma-Team/Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma)）。
3. **非商业与侵权联系**：本汉化项目仅供《泰拉瑞亚》中文社区玩家学习与非商业交流使用。若原模组作者希望将本译文直接合入官方仓库，或对本仓库发布方式有任何异议，请随时通过 Issue 联系，我们将第一时间配合处理。
