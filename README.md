# 星灯 · StarLantern

> 住在桌面上的原神小狐狸向导 —— 本地 AI 桌宠伴侣，能识图定位、翻攻略、带你找回附近漏掉的宝箱。

星灯是一个 Windows 桌面宠物应用（Python + Tk），形象是一只脖子挂着星星奖章的小狐狸「星灯」。它把 **本地视觉模型 + 小地图特征定位 + 离线图鉴数据 + 攻略手记** 组合在一起：按一下 F8 就能知道你在哪张地图、附近还有哪些没拿的宝箱；按一下 F9 就能在游戏里直接问它「这个谜怎么解」「这个圣遗物给谁用」。

游戏图像权利归米哈游（miHoYo / HoYoverse）所有。本项目是非官方粉丝作品，仅供学习交流，不读取游戏内存、不修改游戏文件、不提供任何自动化操作或外挂功能。

---

## 界面预览

| 桌面聊天 | 宝箱地图 | 圣遗物鉴定 |
| --- | --- | --- |
| ![桌面聊天](docs/screenshots/desktop-chat.png) | ![宝箱地图](docs/screenshots/treasure-map.png) | ![单件鉴定](docs/screenshots/relic-judge.png) |

---

## 主要功能

- **识图寻宝（F8）**：抓取原神窗口左上角小地图，用 OCR + SIFT 特征匹配定位当前地图/楼层/坐标，在游戏浮窗里列出 60/120/180 米内未标记的宝箱与解谜点，点击「图文」看现场图和获取条件。
- **图文攻略**：按地图编号和点位编号校验后加载米游社互动地图的点位配图，支持动图、放大、拖动、长文分页，并缓存到本地。
- **本地 AI 对话（F9 / Ctrl+Alt+空格）**：在游戏里用不抢焦点的浮窗和星灯聊天；识图结果会自动附给本地模型作参考（任务名、候选点位），让它告诉你这个谜题/任务该怎么走。
- **本地视觉模型**：Qwen3-VL 2B（llama-server）用于小地图不可用时的 OCR/地名/任务识别；跟随寻宝时不会调用大模型。
- **语音对话**：基于 SenseVoice 的本地语音输入（`sounddevice` + fbank）。
- **圣遗物 / 配装 / 养成手记**：单件鉴定、套装推荐、配队攻略、至冬队伍 7.3、深渊实战库、材料仓库与背包自动扫描。
- **UID 展柜与祈愿分析**：展柜查询、祈愿记录同步与抽卡预算/分析。
- **桌面小狐狸**：分层绘制、鼠标手势、动作与外观偏好；桌宠和游戏内卡片共享聊天记录。

---

## 环境要求

- Windows 10/11（依赖 `windows-capture` 抓取窗口，Tk 桌面界面）
- Python 3.11+（开发环境为 Python 3.13 / 3.14）
- 依赖见 `requirements.txt`

```powershell
python -m pip install -r requirements.txt
python -B pet.py
```

源码直接启动后，关闭星灯再打包：

```powershell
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

`regions.npz`（六张独立地下/区域地图的定位索引）随仓库提供，不含个人截图。更新底图后可运行 `python build_regions.py` 重新生成，需要联网。

运行数据（`illustrations.db` 攻略图片缓存、`treasure.db` 收集标记、聊天记录等）保存在 `%LOCALAPPDATA%\QuestLantern`，不会写进仓库；除按需请求米游社点位信息与图片外，不上传截图和聊天内容。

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

## 目录与代码分工

| 模块 | 职责 |
| --- | --- |
| `pet.py`、`star.py` | 启动桌宠和 Tk 主循环，处理快捷键、界面事件和本地模型 |
| `foxart.py`、`foxmotion.py` | 桌宠分层绘制、鼠标手势、动作和外观偏好 |
| `daylight.py`、`atelier.py`、`companion_ui.py` | 浅色样式、按钮、角色列表、养成手记与桌面视图 |
| `gamechat.py`、`gameview.py`、`desktop_card.py` | 桌面/游戏内聊天卡片与不抢焦点的游戏提示窗 |
| `shot.py`、`pipeline.py` | 抓取游戏窗口，串行调度小地图识别与文字识别 |
| `miniloc.py`、`nearby.py`、`regions.py`、`build_regions.py` | 小地图边框与 SIFT 特征定位、区域/楼层判定、附近点位查询 |
| `vision.py`、`localvl.py` | OCR 与本地视觉模型（Qwen3-VL）识别任务/地名 |
| `guidebook.py`、`guideview.py`、`fieldmap.py`、`maptiles.py` | 图文攻略拉取与展示、游戏浮窗地图、底图瓦片 |
| `treasure.py`、`chart.py` | 宝箱地图、收集状态 SQLite |
| `relic.py`、`relic_single.py`、`relic_board.py`、`relic_sheet.py` | 圣遗物鉴定、配装与看板 |
| `bag_scan.py`、`bag_ui.py`、`bag_vision.py`、`stock.py`、`stock_ui.py` | 背包自动扫描与材料仓库 |
| `showcase.py`、`wishes.py`、`wish_sync.py`、`wish_screen.py`、`uid_scan.py`、`chart.py` | UID 展柜与祈愿分析 |
| `speech_input.py`、`voice_ui.py` | 语音输入与界面 |
| `shortcuts.py`、`growth.py`、`guide_data.json` | 快捷键注册、养成数据与攻略资料 |
| `test_*.py` | 单元测试（`python -B -m unittest -q test_xxx`） |

更完整的架构说明见 [架构说明.md](架构说明.md)，角色口吻设定见 [星灯人设.md](星灯人设.md)。

---

## 测试

```powershell
python -B -m unittest -q test_guides test_geo test_regions test_growth
```

其余 `test_*.py` 覆盖背包、配队界面、对话、寻宝、地图、语音、展柜、祈愿同步等模块，可按需单独运行。

---

## 第三方数据与许可

- 角色/武器/圣遗物/材料名称与图标索引：[genshin-db](https://github.com/theBowja/genshin-db)（许可见 `genshin-db-LICENSE.txt`）
- 装备与材料图标：米哈游公开图片、[miao-plugin](https://github.com/yoimiya-kokomi/miao-plugin)（`miao-plugin-LICENSE.txt`）、原神 Wiki、[genshindev](https://github.com/genshindev/api)
- 窗口捕获：[windows-capture](https://github.com/NiiightmareXD/windows-capture)（`windows_capture_LICENSE.txt`）
- 语音特征：[kaldi-native-fbank](https://github.com/csukuangfj/kaldi-native-fbank)（`fbank-LICENSE.txt`）
- 音频：[sounddevice](https://github.com/spatialaudio/python-sounddevice)（`sounddevice-LICENSE.txt`）

游戏内图像、角色与名称的权利归原权利人所有，本项目仅作学习交流用途。

## License

项目自有代码采用 MIT 许可，见 [LICENSE](LICENSE)。第三方数据与资源的许可归各自作者所有。