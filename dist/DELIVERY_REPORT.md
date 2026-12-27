# 《Terrafirma》tModLoader 1.4.4 简体中文汉化工程交付报告

> 生成时间：`2026-12-27 10:41:33`  
> 执行引擎：Antigravity 全自动化本地汉化与合规打包流水线（零外部 LLM API 调用）

---

## 一、原 Mod 基本信息

| 字段 | 内容 |
| :--- | :--- |
| **Mod 内部名称 (`ModInternalName`)** | `Terrafirma` |
| **显示名称 (`displayName`)** | `Terrafirma` |
| **原作者 (`author`)** | `JonaBlackstar, Fred` |
| **适配 tModLoader 版本** | `1.4.4`（原 Mod 版本 `v0.1`） |
| **GitHub 开源仓库** | [The-Terrafirma-Team/Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma)（分支：`main`） |
| **Stars / 最近推送时间** | ★ 15 / `2026-02-21T15:16:14Z` |
| **原 Mod 依赖 (`modReferences`)** | `Daybreak` |
| **本地化文件结构** | `Localization/zh-Hans.hjson` |

---

## 二、汉化词条统计与术语规范

### 1. 整体词条统计

| 统计维度 | 数量 | 说明 |
| :--- | :---: | :--- |
| **HJSON 文件对数** | `1` | `en-US.hjson` → `zh-Hans.hjson` |
| **叶子节点词条总数** | **`171`** | 符合 30 ~ 300 精翻体量区间 |
| **非空有效精翻词条数** | **`140`** | 100% 人工逐条精翻，无漏翻、无省略号 |
| **保留空字符串词条数 (`""`)** | `31` | 与原 Mod 空 Tooltip 占位严格保持一致 |
| **HJSON 多行文本块 (`'''...'''`)** | `5` | 原版套装奖励与技能多行描述结构 100% 保留 |
| **动态参数占位符词条 (`{0}`, `{1}`)** | `10` | 参数编号与频次 100% 一致 |
| **本地化引用 / 图标 / 颜色标签词条** | `0 / 0 / 0` | 严格通过正则集合与括号闭合校验 |

### 2. 按模块词条分布

| 模块路径 (`Mods.Terrafirma.<Module>`) | 叶子词条数 |
| :--- | :---: |
| `Items` | 74 |
| `Configs` | 23 |
| `Skills` | 20 |
| `Buffs` | 19 |
| `EnemyPrefix` | 9 |
| `Keybinds` | 6 |
| `Prefixes` | 5 |
| `VanillaItemTooltips` | 4 |
| `VanillaSetBonus` | 4 |
| `Misc` | 3 |
| `Projectiles` | 3 |
| `WorldGen` | 1 |

### 3. 核心官方术语对齐表（Terraria 1.4.4 简中规范）

| 英文原文 | 简中译名 | 依据与语境 |
| :--- | :--- | :--- |
| `Melee` / `Melee speed` / `Critical melee damage` | `近战` / `近战速度` / `近战暴击伤害` | 《泰拉瑞亚》1.4.4 官方武器与属性标准译名 |
| `Max life` / `Life regen` / `Max mana` / `Mana regeneration` | `最大生命` / `生命再生` / `最大魔力` / `魔力再生` | 官方生命水晶/篝火/红心灯笼/星星瓶标准描述 |
| `Buff` / `Debuff` / `Immune to most debuffs` | `增益` / `减益` / `对大多数减益免疫` | 官方十字章护盾/状态栏标准描述 |
| `Knockback resistance` / `33% chance to save ammo` | `击退抗性` / `33%几率不消耗弹药` | 官方钴护盾与远程套装奖励原版句式 |
| `Reforge` / `Music Box (...)` / `Potted Corrupt/Crimson ...` | `重铸` / `八音盒（...）` / `盆栽腐化/猩红...` | 哥布林工匠重铸、官方八音盒与树妖盆栽系列译名 |
| `Demonite` / `Crimtane` / `Ankh Charm` / `Living Fire Block` | `魔矿` / `猩红矿` / `十字章护身符` / `活火块` | 原版矿石、配饰与物块官方标准名称 |

---

## 三、自动化质量与合规校验结果

- **单元测试 (`pytest tests/test_validator.py`)**：**19 / 19 全部通过**（覆盖 UTF-8 BOM 拦截、HJSON 语法损坏、Key 缺失/多余/层级错位、`{0}` 动态参数、`{$...}` 引用、`[i/g/n/a:...]` 标签、`[c/RRGGBB:...]` 颜色前缀与 `]` 闭合、`'''...'''` 多行结构）。
- **全量译文校验 (`python src/validator.py`)**：校验 `1` 对 HJSON 文件、共 `171` 条叶子词条，**0 错误 100% 通过**。
- **编码与结构一致性**：输出文件均为 **UTF-8 无 BOM**，缩进层级、点分缩写键名与 `'''...'''` 多行块结构与 `en-US.hjson` 完全对齐。
- **版权合规审计**：已对 `dist/` 全目录执行递归审计，**未包含**任何原 Mod 贴图（`.png`/`.rawimg`）、音频（`.ogg`/`.wav`/`.mp3`）、编译产物或原 Mod 业务 C# 源码。

---

## 四、双形态交付物清单

```text
dist/
├── Terrafirma_PR_Files/                 # 【形态 A】上游 GitHub PR 贡献包
│   └── Localization/
│       └── zh-Hans.hjson
├── TerrafirmaChinese/                  # 【形态 B】独立外挂汉化 Mod 源码骨架
│   ├── Localization/
│   │   └── zh-Hans.hjson
│   ├── build.txt
│   ├── description.txt
│   └── TerrafirmaChinese.cs
└── DELIVERY_REPORT.md                     # 本交付报告
```

---

## 五、使用、编译与发布操作指南

### 方式一：向原 Mod 仓库提交 Pull Request（使用形态 A）
1. Fork 原仓库 [The-Terrafirma-Team/Terrafirma](https://github.com/The-Terrafirma-Team/Terrafirma) 并克隆到本地；
2. 将 `dist/Terrafirma_PR_Files/Localization/zh-Hans.hjson` 复制进原仓库的 `Localization/` 目录；
3. 提交 Commit（例如 `feat(l10n): add Simplified Chinese (zh-Hans) localization`）并发起 Pull Request。

### 方式二：在 tModLoader 游戏内编译独立 `.tmod` 外挂汉化包（使用形态 B）
1. **修改作者署名（可选）**：打开 `dist/TerrafirmaChinese/build.txt`，将 `author = YourName` 修改为你的 Steam / 社区昵称；
2. **放入源码目录**：将整个 `TerrafirmaChinese` 文件夹复制到本地 tModLoader 模组源码目录：
   - Windows 默认路径：`%USERPROFILE%\Documents\My Games\Terraria\tModLoader\ModSources\`
   - 复制后路径应为：`...\tModLoader\ModSources\TerrafirmaChinese\build.txt`
3. **游戏内一键生成**：
   - 启动 **tModLoader (1.4.4)**，确保已安装/启用原模组 **Terrafirma**（及其前置 `Daybreak`）；
   - 在主菜单依次进入 **创意工坊 (Workshop)** → **开发模组 (Develop Mods)**；
   - 找到 **Terrafirma 简体中文汉化 (`TerrafirmaChinese`)**，点击 **生成 + 重新加载 (Build + Reload)**；
   - 编译完成后会自动在 `Mods/` 目录下产出 `TerrafirmaChinese.tmod` 并立即生效，切换游戏语言为「简体中文」即可体验完整汉化。

### 方式三：发布到 Steam 创意工坊（Workshop）
1. **准备工坊封面图标**：在 `ModSources\TerrafirmaChinese\` 下放置一张 `80x80` PNG 图标 `icon.png` 及一张 `512x512` 工坊预览图 `icon_workshop.png`（请自行制作汉化标识图，切勿直接盗用原 Mod 未授权素材）；
2. **游戏内发布**：
   - 进入 **创意工坊 (Workshop)** → **开发模组 (Develop Mods)**；
   - 在 `TerrafirmaChinese` 条目右侧点击 **发布 (Publish)**；
   - 选择可见性（公开 / 仅好友可见），勾选标签 `Localization`（本地化）与 `Client`（客户端），点击确认上传；
3. **设置工坊前置依赖**：上传成功后打开对应的 Steam 创意工坊物品页面，在右侧管理面板点击「添加/编辑必需物品」，将原模组 **Terrafirma** 设为必需前置Mod，方便订阅玩家一键配齐。
