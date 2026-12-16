# annual-recap-film

把散落一整年的苹果相册照片、实况（Live Photo）和视频，剪成一支 **节奏卡点、多图层质感、电影级调色** 的年度回顾短片。

> Turn a year of macOS Photos, Live Photos, and videos into a beat-locked, multi-layered 16mm or vertical annual recap film—complete with Apple Vision foreground cutouts, HDR→SDR tone mapping, and framing QA.

---

## 核心特色 / Highlights

- **全量相册智能筛选**：直接只读分析本地 `Photos.sqlite` 与缩略图缓存，按美学分、旅行 GPS 聚簇、自定义胶片/运动相机相册（如 Dazz / Insta360）与月度时间线筛选高光素材，预览挑定后再批量导出。
- **两种高审美成片风格**：
  - **风格 A｜4:3 16mm 多图层 MV 风（BRTHR / *YUKON* 灵感）**：1440×1080 复古电影画幅、片孔闪白预览转场、手写颤动标题、Vision 前景抠图「背景 → 巨型排版 → 主角」三层穿插、随鼓点叠加倾斜拍立得卡牌、双画中画 PiP、Kodak 500T 三联竖版胶片框、慢快门残影、霓虹棱镜网格、双重曝光、十字星芒、`FIN` 衬线 + 赤陶红片尾。
  - **风格 B｜3:4 竖屏叙事踩点风**：1080×1440，贴合音乐重拍与乐句推进（0.5–1.0s 副歌轻快节奏），开场三联实况分屏，搭配实况与真实运动片段流畅剪辑。
- **全流程工程与画面质量保障**：
  - 原生 `sips` 解码 `.heic` 并附带分辨率与亮度校验，确保每张画面清晰完整。
  - 自动检测 iPhone 10-bit HLG/PQ HDR 视频并应用 `zscale + hable` 色调映射，保留真实高光与肤色层次。
  - **严格主角构图与全片唯一性校验**：全片写真素材保持每张唯一出现、主角专属大字抠图穿插、竖版三联胶片框全员采用竖图直接原画幅裁切，保持最佳视觉呼吸感。
  - **人物与宠物机位精确校准**：渲染前生成带 `25%/50%/75%` 参考线的未裁切视频总览表，逐段校准纵向取景重心（`y_bias`），让奔跑的宠物、演出与街景主体完整居中呈现。

---

## 环境要求 / Requirements

- **macOS**（推荐 Apple Silicon，系统支持 Vision 前景抠图与 `sips`）
- 授予终端 / Agent **照片图库只读与 Photos 导出权限**
- `Python 3.9+` 搭配 `Pillow`、`opencv-python` (`cv2`)、`numpy`、`scipy`
- `ffmpeg`（包含 `libx264`、`zscale`、`aac`）
- Xcode Command Line Tools（用于首次编译 [scripts/cutout.swift](./scripts/cutout.swift)）

---

## 快速使用 / Quick Start

1. **安装 Skill**：将本目录复制到你的全局或项目技能目录：
   ```bash
   cp -R annual-recap-film ~/.agents/skills/annual-recap-film
   ```
2. **授权相册**：确认 macOS「隐私与安全性 → 照片」已对你的终端/编辑器放行，且 `Photos.app` 当前打开的是你的主力图库。
3. **对 AI 这样说**：
   - *"用 `annual-recap-film` 扫描我 2026 年整个相册里的照片和视频，挑一首节奏感好的英文歌，做一条 4:3 16mm 多图层叠加风格的年度回顾，重点收录我和宠物的日常与城市旅行。"*
   - 或直接附上你喜欢的 MV 风格链接：*"按这个参考视频的多图层复古风格，帮我用 `annual-recap-film` 剪一条 2026 年度回顾。"*

---

## 目录结构 / Structure

```text
annual-recap-film/
├── SKILL.md                              # 核心执行流程与黄金法则
├── README.md                             # 本说明文档
├── references/
│   ├── visual-styles.md                  # 4:3 16mm 多图层与 3:4 竖屏两套风格与特效说明
│   ├── curation-and-framing-rules.md     # 选图、构图与 y_bias 校准规范
│   └── macos-photos-pitfalls.md          # Photos.sqlite / AppleScript / HEIC / HDR / Vision 工程手册
└── scripts/
    ├── cutout.swift                      # macOS Vision 前景抠图工具源码
    ├── survey_photos.py                  # 只读盘点相册 + 本地缩略图拼图生成器
    ├── export_and_prep.py                # 分批导出 + sips 转码 + HDR->SDR + 构图参考线表
    ├── analyze_bgm.py                    # 响度均衡 + BPM / 鼓点 / 能量段提取
    └── effects_lib.py                    # 可复用 16mm/BRTHR 多图层合成引擎库
```
