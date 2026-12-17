# 🎬 Short Drama Downloader

**多平台短剧一键下载与无损合成工具**——带浏览器操作界面，粘贴播放页链接或剧名，自动下载全部剧集、逐集校验防漏集，并合成为可连续播放的全剧成片。

## ✨ 功能

- **多平台识别**：自动识别 13 个短剧剧场域名（YourChannel / NetShort / Narto Drama / ShortMax / DramaBox / ReelShort / StardustTV / KalosTV / GoodShort / FlickReels / MoboReels / StoryReel 等）
- **下载适配**：YourChannel（API 直连）、NetShort（播放页链接，签名直链由本机 Edge 解析）、**Narto Drama 多剧场**（播放页链接直连，免登录免浏览器，覆盖 BibiShort 等 35+ 片源剧场）；其余平台持续适配中
- **四种输入**：剧名（实时全局检索）/ 播放页 URL / playlet_id / 北斗任务链接（`inbeidou.cn/task-detail?task_id=…` 自动定位取剧）
- **实时检索**：搜索时实时拉取北斗任务池全量窗口（8 平台 × 各 200 条，含 dramawave）+ 11 平台上新面板索引 + **Narto Drama 免登录站内搜索**（`/search?q=` 通道，候选可一键「用此剧」）
- **原档下载**：优先原档 MP4（720p/1080p，按片源实际分辨率），失败自动回落 HLS 流；字幕为画面烧录式，随视频获取
- **防漏集校验**：逐集体积/时长/可解码校验，并与官方总集数比对
- **无损合成（v2.6.0 加固）**：concat 流复制拼接（参数一致剧零转码损失）。合成前自动探测各集编码参数：片源普遍存在**分集混装**（同一部剧混装不同分辨率/帧率/编码，如 HEVC 720p 与 576p、24fps 与 30fps），MP4 单视频轨只有一份 SPS/PPS，直接拼接会从参数切换集开始彩虹噪声/黑屏（ffmpeg 软解容忍但常见播放器硬解必坏），播放器反复重建解码器还会卡顿假死——工具检测到混装时自动**全剧统一转码 H.264**（CRF18 视觉无损档，参数一致剧不受影响），并对时间戳归一（片源视频轨普遍带 +0.1s 头部偏移，直接拼接会在接缝产生卡顿）；合成后做时长校验，时间轴异常直接报错不产出坏文件。**v2.6.0 补齐音频混装修复**：除视频外还探测音频 profile（HE-AAC / HE-AACv2 / LC），混装时全剧音频统一 AAC-LC 128k，避免单条音轨混装造成 `Invalid data` 解码错误与播放器卡死。成片与分集保存在同一输出目录
- **下载与合成彻底分离（v2.7.0）**：下载任务**只下载 + 校验，绝不自动合成**；完成后状态显示「下载完成 · 可合成」并附「合成」按钮，由用户手动触发合成。合成也可作用于任意包含分集的文件夹（导入后手动合成）。下载完成 ≠ 可合成：分集有缺时显示「下载完成 · 有缺集」，需补齐后再合成，避免误产出不完整成片
- **统一命名规则**：下载分集文件夹以**剧名**命名（如 `Divorced in the Morning, Billionaire's Wife by Night`，原样保留大小写/空格/逗号/撇号，无 slug、无前后缀）；合成成片按**《剧场名-剧名》**命名（如 `YourChannel-Divorced in the Morning, Billionaire's Wife by Night.mp4`），剧场名随片源（YourChannel / NetShort / Narto Drama 等）。下载与合成两条流程均遵循此规则
- **导入文件夹兼容任意分集命名（v2.7.2）**：手动合成扫描支持纯数字文件名（`1.mp4` / `01.mkv` / `001`，可无扩展名）、`ep01.mp4` / `Ep1.mkv`、`Episode 3.mp4`、`s01e04.mp4` 等，按集号数字排序（非字典序），非视频/装饰名自动忽略、同集多后缀取体积最大者。外部已下载、非本工具命名的分集目录可直接导入合成
- **多任务并行/排队**（v2.4.0）：可在输入框一次粘贴多条链接（换行/分号分隔），每个任务独立解析、独立进度、独立状态；并行上限 2，超出的自动排队；单任务失败被隔离（不影响其他任务），同剧目重复提交自动去重；支持单个取消、移除、一键清除已完成
- **任务池管理**：一键清除本地缓存（下次搜索自动重新拉取实时数据）
- **日志**：实时界面日志 + 自动落盘 `logs/`，一键清空；导出路径可填写或点「浏览」选择

## 📦 安装

1. 从 [Releases](../../releases) 下载：
   - `ShortDramaDownloader-2.7.2-Setup.exe` — 安装版（含开始菜单/桌面快捷方式、卸载项）
   - `ShortDramaDownloader2.7.2.exe` — 免安装单文件版（已内置 ffmpeg，双击即用）
2. 双击运行，浏览器会自动打开控制台（`http://127.0.0.1:8765`）
3. 剧名搜索为实时全局检索，无需手动刷新任务池索引

> NetShort 下载需要本机 **Microsoft Edge**（Windows 10/11 自带，无需额外安装）。
> 从源码运行：`pip install requests websocket-client imageio-ffmpeg` → `python src/yc_tool_server.py`

## 🚀 使用

1. **输入剧目**：
   - YourChannel：粘贴播放页链接（`yourchannel.ai/pagesSub/player?id=…`）或北斗任务链接
   - NetShort：粘贴播放页链接（`web.netshort.com/episode/<slug>-<id>`），工具自动枚举全部分集
   - Narto Drama：粘贴播放页链接（`narto-drama.com/detail/watch/<slug>`，含 BibiShort 等片源的 `/search/import` 导入链接），工具自动枚举全部分集并直链下载
   - **北斗非 YC 源任务自动定位**：粘贴 dramawave / dramabox 等非 YC 平台的任务详情链接，工具自动按剧名在 Narto Drama 定位对应片源并就绪下载（例：dramawave task 1062568559 → 《Love Games with My Dragon Boss》51 集）
   - **直链 CDN 拦截自动降级**：Narto 部分片源（bibishort 等，托管于 hakunaymatata/CloudFront）直链被 CDN Function 拦截（实测 428 Precondition Required），工具自动探测并降级为站方边缘代理流（`force=1&force_edge=1&no_cache=1`，与站点播放器自身降级逻辑一致）
   - 剧名搜索为实时检索北斗任务池 + 面板索引（新上架剧可能不在池中，此时用链接直连）
2. **开始下载**：输出根目录支持「浏览」选择，工具在其下以**剧名**建分集文件夹（如 `YourChannel-Divorced in the Morning, Billionaire's Wife by Night` 的剧名部分），分集保存在该文件夹，进度实时显示。**下载任务只下载，不自动合成**
   - **多剧批量**：点「添加为任务」把当前输入（可多条链接，换行/分号分隔）加入任务队列；任务表显示每部剧的状态、进度条、失败集与输出目录，并行 2 个、其余排队
   - 下载完成后显示「下载完成 · 可合成」或「下载完成 · 有缺集」；点「取消」在下一集边界立即停止并释放并行位；「清除已完成任务」只清终态任务，不影响运行中的任务
3. **手动合成**（两种入口，均需用户主动触发）：
   - **入口 A — 任务行「合成」按钮**：下载完成且分集齐全的任务，点该行的「合成」按钮即把此目录的合成加入队列
   - **入口 B — 导入文件夹合成**：在「合成」区填入或「浏览」选择任意包含分集的文件夹（`1.mp4` / `01.mkv` / `ep01.mp4` / `Episode 3.mp4` 等命名均可，按集号数字排序），点「导入文件夹并合成」（留空则合成最近下载目录）。工具扫描分集、按集号合成，成片按**《剧场名-剧名.mp4》**命名并与分集在同一目录；文件不足 2 集 / 目录不存在会即时提示错误
   - 合成成片沿用 v2.6.0 的根因修复（视频/音频参数混装统一转码、时长校验异常拒绝产出）
4. **导出日志**：路径可填写或点「浏览」选择，留空默认存桌面

## ⚠️ 说明

- YourChannel 官网搜索接口已停用（实测任何参数均返回「短剧未找到」），剧名检索走北斗智影（inbeidou.cn）任务池
- NetShort 接口对请求/响应做了加密处理，工具不逆向加密，而是用本机 Edge 以真实浏览器取播放器实际请求的签名直链（有效期数小时）
- Narto Drama 为多剧场聚合站（BibiShort / MicroDrama 等 35+ 片源）：分集经其边缘域 refresh-source 端点实时获取，免登录。片源直链分两类：BibiShort 等源为 CDN 直链 MP4（无损转存）；dramawave 等源为站方代理 HLS 流（ffmpeg 无损 remux，`aac_adtstoasc`）
- Narto 站内搜索的 AJAX 接口需登录（实测 `login_required:true`），工具改走免登录的 `/search?q=` SSR 渲染页解析结果（JSON-LD 清单）
- Narto 边缘域对并发极敏感：refresh-source 请求已改为**全局单路串行 + 冷却闸门**（服务端 429 冷却最长 180s，冷却期内不再打点，避免越重试冷却越久）；个别集首轮失败会自动串行补拉一次
- 部分片源的直链托管在 TikTok CDN（`*.tiktokcdn.com`），该域名在部分网络环境下不可达（连接超时），此类剧集无法下载，任务会明确标记失败集而非静默跳过
- 成片为片源原始编码（H.264/HEVC），主流播放器直接可播；部分旧版剪辑软件需转码
- 仅支持上述平台的公开剧集；字幕为片源烧录式，工具不生成独立字幕文件
- 请遵守各平台服务条款，下载内容仅限授权范围内的内部素材使用

## 🛠️ 构建 exe

```
pip install pyinstaller imageio-ffmpeg requests websocket-client
pyinstaller --onefile --name ShortDramaDownloader ^
  --hidden-import websocket ^
  --add-binary "<imageio_ffmpeg 路径>\ffmpeg-win-x86_64-v9.0.2.exe;." ^
  src/yc_tool_server.py
```

## 🧪 测试

```
python verify_naming.py        # 统一命名规则验证（剧名文件夹/剧场名-剧名成片/各剧场来源/撇号等非法字符）9/9
python verify_server_v270.py  # v2.7.0 流程拆分验证（下载不自动合成/导入文件夹合成/错误提示/状态区分/多任务失败隔离）6/6
python verify_scan_v272.py    # v2.7.2 分集命名扫描验证（纯数字/ep/episode/sNNeNN/混合/排序/去重/过滤/真实合成）10/10
python tests_headless.py   # 无头管线测试（搜索/获取/下载/校验/合成）
python tests_regress.py    # 回归验证（播放/检索/任务链接定位/任务池刷新清除/合成）
python tests_ui.py         # 界面端点验证
python verify_final.py     # 双平台全量验证（含下载、合成接缝连续性检查）
```

## 更新记录

- **v2.7.2**：修复导入外部已下载分集后无法合成——扫描逻辑原本只认 `epNN.mp4`，纯数字命名（`1.mp4` / `01` / `40.mp4`）被全部忽略；现兼容纯数字、`epNN` / `eNN` / `Episode N` / `sNNeNN` 前缀及多种视频扩展名，按集号数字排序、同集取体积最大、过滤小文件，保留原有 `ep01.mp4` 支持。打包版同步修复并补 PATH 中 ffmpeg 路径
- **v2.7.1**：统一命名规则——下载分集文件夹以剧名原样命名（无 slug/前后缀）；合成成片按《剧场名-剧名.mp4》命名；下载与合成两流程均遵循。修复剧名含单引号（如 `Billionaire's`）时 concat 清单路径被截断导致合成失败的问题
- **v2.7.0**：下载与合成拆分为两个独立流程——下载任务只下载+校验，绝不自动合成，完成后标记「可合成」由用户手动触发；新增「导入文件夹合成」入口（扫描任意含分集目录）；明确区分「下载完成」「可合成」「已合成」状态并给出缺集/错误提示；多任务下载行为保持稳定（并行/排队/失败隔离/去重）
- **v2.6.0**：修复合成成片黑屏/彩虹花屏/卡死——视频 4 种分辨率混装 + 音频 HE-AAC/HE-AACv2 混装，统一按多数派分辨率转 H.264 CRF18 且全剧音频统一 AAC-LC；Narto 取流改单路串行 + 冷却闸门
- **v2.0.1**：修复合成视频卡顿——逐集归一化视频轨起始时间戳并截除片尾静音填充（均为流拷贝零转码），拼接点最大帧跳变从 0.194s 降至 ≤0.046s，成片帧率恢复精确 30fps
- **v2.0.0**：多平台升级（YourChannel + NetShort 下载、11 平台识别、跨平台面板索引、实时全局检索）

## License

MIT — 详见 [LICENSE](LICENSE)
