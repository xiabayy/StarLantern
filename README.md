# 星灯 · StarLantern

> 住在桌面上的原神小狐狸向导 —— 本地 AI 桌宠伴侣，能识图定位、翻攻略、带你找回附近漏掉的宝箱。

星灯是一个 Windows 桌面宠物应用（Python + Tk），形象是一只脖子挂着星星奖章的小狐狸「星灯」。它把 **本地视觉模型 + 小地图特征定位 + 离线图鉴数据 + 攻略手记** 组合在一起：按一下 F8 就能知道你在哪张地图、附近还有哪些没拿的宝箱；按一下 F9 就能在游戏里直接问它「这个谜怎么解」「这个圣遗物给谁用」。

游戏图像权利归米哈游（miHoYo / HoYoverse）所有。本项目是非官方粉丝作品，仅供学习交流，不读取游戏内存、不修改游戏文件、不提供任何自动化操作或外挂功能。

---

## 桌面小狐狸 · 星灯

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/fox/snow-idle.webp" alt="奶油白狐 星灯" width="200"><br>
      <b>奶油白狐（默认）</b><br>
      青绿色围巾 · 星星奖章 · 耳尖小叶子
    </td>
    <td align="center" width="50%">
      <img src="docs/fox/ember-idle.webp" alt="枫叶赤狐 星灯" width="200"><br>
      <b>枫叶赤狐</b><br>
      橙红毛色 · 青蓝围巾 · 暖色眼睛
    </td>
  </tr>
</table>

> 想亲手玩一玩？把仓库克隆或下载到本地后，用浏览器打开 [`docs/fox-demo.html`](docs/fox-demo.html) 即可离线互动：靠近挥手、摸头、逗尾巴、喂饼、换毛色、拎起来拖动、打盹叫醒，右键还有和客户端一致的「外观与互动」菜单。素材来自 `docs/fox/`，由 `src/foxart.py` 逐帧绘制导出。

### 和星灯互动

| 互动 | 星灯的反应 |
| --- | --- |
| 鼠标在附近移动 | 眼睛跟着鼠标看；鼠标靠近时会主动挥挥爪（32 秒冷却） |
| 单击身体 | 跳一下打招呼；在客户端里同时打开/收起对话卡片 |
| 按住头顶约半秒，或在头顶来回轻轻划 | 眯眼笑、冒出爱心：**摸摸脑袋** |
| 点它右后侧的尾巴 | 尾巴乱摇、笑得眯眼：**逗逗尾巴** |
| 按住拖动 | 被拎起来（晃脚、耷拉耳朵），松手“咚”地落地，并记住新位置 |
| 鼠标悬停在它身上 | 出现快捷按钮条：**喂饼** / **换毛色** / **打盹·叫醒** |
| 右键点击 | 「外观与互动」菜单：奶油白狐 / 枫叶赤狐、喂一块烤饼、摸摸脑袋、挥挥爪、逗逗尾巴、打盹 / 叫醒、减少待机动作 |
| 喂一块烤饼 | 捧着烤饼啃、冒小心心和碎屑 |
| 闲置约 85 秒不理会 | 自己趴下打盹（飘 Z 字），点一下会醒来挥爪 |
| 拖动、换毛色、减少待机动作 | 外观与“减少待机动作”偏好保存在本机 `fox-style.json`；位置也会记住 |

小狐狸完全由代码实时绘制（`src/foxart.py`，贝塞尔路径分层，无外部立绘素材），动作状态机与手势判定在 `src/foxmotion.py`，窗口与鼠标事件在 `src/pet.py`。

---

## 界面预览

| 桌面聊天 | 宝箱地图 | 圣遗物鉴定 |
| --- | --- | --- |
| ![桌面聊天](docs/screenshots/desktop-chat.png) | ![宝箱地图](docs/screenshots/treasure-map.png) | ![单件鉴定](docs/screenshots/relic-judge.png) |

### F8 定位导航 · 游戏内实机截图

| ① 宝箱地图（F8 筛选） | ② 游戏内定位浮窗 | ③ 图文攻略与标记 |
| --- | --- | --- |
| ![宝箱地图](docs/screenshots/treasure-map.png) | ![游戏内定位浮窗](docs/screenshots/position-hud.png) | ![图文攻略浮窗](docs/screenshots/position-guide.png) |

定位浮窗会显示最近宝箱（如 `最近宝箱 1/8`）、目标名称与编号（`被束缚的宝箱 · 瑶光滩 #6335`）、方向与距离（`小地图 7 点方向 · 南` / `约 11 米`），并提供 `定位 / 只找箱子 / 图文 / 下一个 / 标记开` 与 `聊天 / 跟随 / 收起`；点 `图文` 可查看现场图、获取方法与 `标记已收集`。完整说明见 [docs/定位导航.md](docs/定位导航.md)。

---

## 主要功能

- **识图寻宝（F8）**：抓取原神窗口左上角小地图，用 OCR + SIFT 特征匹配定位当前地图/楼层/坐标，在游戏内定位浮窗里列出附近未标记的宝箱与解谜点，显示「小地图 7 点方向 · 南 / 约 11 米」这类方向距离，支持定位 / 只找箱子 / 跟随 / 下一个 / 标记开，点击「图文」看现场图和获取方法。
- **图文攻略**：按地图编号和点位编号校验后加载米游社互动地图的点位配图，支持动图、放大、拖动、长文分页，并缓存到本地。
- **本地 AI 对话（F9 / Ctrl+Alt+空格）**：在游戏里用不抢焦点的浮窗和星灯聊天；识图结果会自动附给本地模型作参考（任务名、候选点位），让它告诉你这个谜题/任务该怎么走。
- **本地视觉模型**：Qwen3-VL 2B（llama-server）用于小地图不可用时的 OCR/地名/任务识别；跟随寻宝时不会调用大模型。
- **语音对话**：基于 SenseVoice 的本地语音输入（`sounddevice` + fbank）。
- **圣遗物 / 配装 / 养成手记**：单件鉴定、套装推荐、配队攻略、至冬队伍 7.3、深渊实战库、材料仓库与背包自动扫描。
- **UID 展柜与祈愿分析**：展柜查询、祈愿记录同步与抽卡预算/分析。
- **桌面小狐狸**：两套毛色、鼠标手势、喂饼/摸摸/逗尾巴/打盹等互动，桌宠和游戏内卡片共享聊天记录。

---

## 快速开始

- Windows 10/11（依赖 `windows-capture` 抓取窗口，Tk 桌面界面）
- Python 3.11+（开发环境为 Python 3.13 / 3.14）
- 依赖见 `requirements.txt`

```powershell
python -m pip install -r requirements.txt
python -B src\pet.py
```

运行单元测试（在仓库根目录执行）：

```powershell
$env:PYTHONPATH = ".\src;.\tests"
python -B -m unittest -q test_guides test_geo test_regions test_growth
python -B tests\check_region_huds.py
```

关闭源码启动的星灯后打包（在 `src` 目录执行）：

```powershell
Set-Location .\src
python -m PyInstaller --noconfirm StarLantern.spec
Copy-Item -LiteralPath .\星灯人设.md -Destination .\dist\星灯人设.md
```

### 外部大体积依赖（不随本仓库分发）

以下内容体积较大或与个人环境/版本相关，需要自行放置到 `%LOCALAPPDATA%\QuestLantern`：

| 目录 | 用途 | 来源 |
| --- | --- | --- |
| `vision\` | Qwen3-VL 2B 模型、视觉投影文件及 `llama-server` | 本地部署的 llama.cpp 服务 |
| `speech\` | SenseVoice 2024-07-17 int8 语音识别模型（model.int8.onnx、tokens.txt 等） | [sherpa-onnx 模型页面](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html) |
| `surface-v1\` | 提瓦特地表定位索引（xy.npy、z.npy、proj.npz、rc.idx） | 本机生成 |

`src/regions.npz`（六张独立地下/区域地图的定位索引）随仓库提供，不含个人截图。更新底图后可运行 `python tools/build_regions.py` 重新生成（写入 `src/regions.npz`），需要联网。

运行数据（`illustrations.db` 攻略图片缓存、`treasure.db` 收集标记、聊天记录、`fox-style.json` 等）都保存在 `%LOCALAPPDATA%\QuestLantern`，不会写进仓库；除按需请求米游社点位信息与图片外，不上传截图和聊天内容。

---

## 快捷键

| 按键 | 作用 |
| --- | --- |
| `F8`（或 `Ctrl+Alt+Q`） | 在原神大世界识图寻宝（保持左上角小地图完整） |
| `F8`（游戏内浮窗） | 开启跟随 |
| `F9`（或 `Ctrl+Alt+空格`） | 在游戏里打开/收起聊天卡片 |
| `F11` | 桌面宝箱地图在宽屏地图与点位列表间切换 |

快捷键冲突或没反应时，桌面右键星灯 → **快捷键自检**。独占全屏下切换输入焦点可能使游戏最小化，建议使用无边框窗口模式。

---

## 仓库结构

```text
StarLantern/
├── README.md              项目说明
├── LICENSE                MIT 许可（项目自有代码）
├── requirements.txt       Python 依赖
├── src/                   运行时代码 + 随程序打包的数据包 / 图鉴 / 配置
│   ├── pet.py  star.py    入口：桌面小狐狸窗口与 Tk 主循环
│   ├── foxart.py  foxmotion.py  小狐狸绘制与手势状态机
│   ├── miniloc.py  nearby.py  regions.py  小地图定位与附近点位
│   ├── gamechat.py  gameview.py  guideview.py  ...
│   ├── *.json  *.pack  *.npz  *.png  随包数据（图鉴、图片包、定位索引等）
│   ├── 星灯人设.md        角色口吻与台词设定（运行时读取）
│   └── StarLantern.spec   PyInstaller 打包配置
├── tests/                 单元测试与手动界面检查脚本（test_*.py、check_*.py）
├── tools/                 离线数据重建 / 采集脚本（不参与运行）
│   ├── build_regions.py   重建区域定位索引
│   ├── collect_art.py  pack_art.py  collect_portraits.py  重建图片包
│   ├── refresh_abyss.py  import_reference.py  export_archive.py  资料维护
├── docs/                  文档、截图与互动演示
│   ├── 架构说明.md        完整架构、数据边界与各模块职责
│   ├── 定位导航.md        F8 定位导航流程与游戏内实机浮窗说明
│   ├── screenshots/       界面截图（含 position-hud / position-guide 定位系列）
│   ├── fox/               小狐狸动作 WebP 素材 + 生成脚本 build_assets.py
│   └── fox-demo.html      浏览器里的可互动演示
└── licenses/              第三方许可文件（genshin-db、miao-plugin 等）
```

运行时模块按扁平结构互相导入，并和它读取的数据文件（`atlas.json`、`regions.npz`、`art.pack`、`星灯人设.md` 等）放在同一目录 `src/` 下；移动文件时请保持它们在同一目录。完整模块分工见 [docs/架构说明.md](docs/架构说明.md)，角色口吻设定见 [src/星灯人设.md](src/星灯人设.md)。

---

## 第三方数据与许可

- 角色/武器/圣遗物/材料名称与图标索引：[genshin-db](https://github.com/theBowja/genshin-db)（许可见 [`licenses/genshin-db-LICENSE.txt`](licenses/genshin-db-LICENSE.txt)）
- 装备与材料图标：米哈游公开图片、[miao-plugin](https://github.com/yoimiya-kokomi/miao-plugin)（[`licenses/miao-plugin-LICENSE.txt`](licenses/miao-plugin-LICENSE.txt)）、原神 Wiki、[genshindev](https://github.com/genshindev/api)
- 窗口捕获：[windows-capture](https://github.com/NiiightmareXD/windows-capture)（[`licenses/windows_capture_LICENSE.txt`](licenses/windows_capture_LICENSE.txt)）
- 语音特征：[kaldi-native-fbank](https://github.com/csukuangfj/kaldi-native-fbank)（[`licenses/fbank-LICENSE.txt`](licenses/fbank-LICENSE.txt)）
- 音频：[sounddevice](https://github.com/spatialaudio/python-sounddevice)（[`licenses/sounddevice-LICENSE.txt`](licenses/sounddevice-LICENSE.txt)）

游戏内图像、角色与名称的权利归原权利人所有，本项目仅作学习交流用途。

## License

项目自有代码采用 MIT 许可，见 [LICENSE](LICENSE)。第三方数据与资源的许可归各自作者所有。