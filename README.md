# annual-recap-film

把散落一整年的苹果相册照片、实况（Live Photo）和视频，剪成一支 **节奏卡点、多图层质感、电影级调色** 的年度回顾短片。

> Turn a year of macOS Photos, Live Photos, and videos into a beat-locked, multi-layered 16mm or vertical annual recap film—with Apple Vision foreground cutouts, HDR→SDR tone mapping, and strict framing QA.

---

## 核心特色 / Highlights

- **全相册智能挖掘（不只看收藏）**：直接只读分析本地 `Photos.sqlite` 与缩略图缓存，按美学分、旅行 GPS 聚簇、自定义胶片/运动相机相册（如 Dazz / Insta360）与月度时间线筛选高光素材，先看图再导出，避免 iCloud 盲拉卡死。
- **两种高审美成片风格**：
  - **风格 A｜4:3 16mm 多图层 MV 风（BRTHR / *YUKON* 灵感）**：1440×1080 复古电影画幅、片孔闪白预览转场、手写颤动标题、Vision 前景抠图「背景 → 巨型排版 → 主角」三层穿插、随鼓点叠加倾斜拍立得卡牌、双画中画 PiP、Kodak 500T 三联竖版胶片框、慢快门残影、霓虹棱镜网格、双重曝光、十字星芒、`FIN` 衬线 + 赤陶红片尾。
  - **风格 B｜3:4 竖屏叙事踩点风**：1080×1440，贴合音乐重拍与乐句推进（0.5–1.0s 副歌轻快节奏），开场三联实况分屏，摒弃廉价土味 Ken Burns 放大模板。
- **把所有实战踩坑规则内置进工作流**：
  - 自动规避 `ffmpeg` 直解 `.heic` 变黑块 / 单瓦片 Bug（强制 `sips` 解码 + 分辨率亮度断言）。
  - 自动检测 iPhone 10-bit HLG/PQ HDR 视频并执行 `zscale + hable` 色调映射，彻底避免过曝泛白。
  - **严格零重复与主角纪律**：程序化校验全片照片 0 重复；朋友不占主角大字抠图位；三联胶片框严禁塞入横图、禁止先 4:3 再 3:4 二次裁切。
  - **人物/宠物机位校准**：渲染前先生成带 `25%/50%/75%` 参考线的未裁切视频总览表，逐段校准纵向取景重心（`y_bias`），确保跑动的小狗、演出、街景主体完整居中不被切掉。

---

## 环境要求 / Requirements

- **macOS**（推荐 Apple Silicon，系统需支持 Vision 前景抠图与 `sips`）
- 授予终端 / Agent **照片图库只读与 Photos 导出权限**
- `Python 3.9+` 搭配 `Pillow`、`opencv-python` (`cv2`)、`numpy`、`scipy`
- `ffmpeg`（需包含 `libx264`、`zscale`、`aac`）
- Xcode Command Line Tools（用于首次编译 [scripts/cutout.swift](./scripts/cutout.swift)）

---

## 快速使用 / Quick Start

1. **安装 Skill**：将本目录复制到你的全局或项目技能目录：
   ```bash
   cp -R annual-recap-film ~/.agents/skills/annual-recap-film
   ```
2. **授权相册**：确认 macOS「隐私与安全性 → 照片」已对你的终端/编辑器放行，且 `Photos.app` 当前打开的是你的主力图库。
3. **对 AI 这样说**：
   - *"用 `annual-recap-film` 看一下我 2026 年相册里所有的照片和视频，不用只局限于收藏。帮我挑一首节奏感好的英文歌，做一条 4:3 16mm 多图层叠加风格的酷炫年度回顾，我平时经常和我的小狗一起出门、去过几个城市旅行。"*
   - 或直接附上你喜欢的 MV 风格链接：*"按这个参考视频的多图层复古风格，帮我用 `annual-recap-film` 剪一条 2026 年度回顾。"*

---

## 目录结构 / Structure

```text
annual-recap-film/
├── SKILL.md                              # 核心执行流程与黄金法则
├── README.md                             # 本说明文档
├── references/
│   ├── visual-styles.md                  # 4:3 16mm 多图层与 3:4 竖屏两套风格与特效说明
│   ├── curation-and-framing-rules.md     # 选图纪律、防重复、横竖图防误裁与 y_bias 校准规范
│   └── macos-photos-pitfalls.md          # Photos.sqlite / AppleScript / HEIC / HDR / Vision 工程手册
└── scripts/
    ├── cutout.swift                      # macOS Vision 前景抠图工具源码
    ├── survey_photos.py                  # 只读盘点相册 + 本地缩略图拼图生成器
    ├── export_and_prep.py                # 分批导出 + sips 转码 + HDR->SDR + 构图参考线表
    ├── analyze_bgm.py                    # 响度均衡 + BPM / 鼓点 / 能量段提取
    └── effects_lib.py                    # 可复用 16mm/BRTHR 多图层合成引擎库
```
