# 余量 · ai-attention

**轮到我干的还有几件？我还有没有精力再开一个活儿？**

点开 Mac 菜单栏或右键点 Windows 托盘，就能看到**几件事等你拍板、你大概要花几分钟、哪些建议明天再看**。不用自己填工时。工作台还能看各个 AI 的进度和额度、换形象、设专注时长，或让两个模型讨论后把结论交给你。

[下载读者安装包 ai-attention.zip](https://github.com/loki2046-mao/ai-attention/releases/latest/download/ai-attention.zip) · [看收工清单](#收工前看哪几件) · [看开会过程](#两个-ai-怎么自己开会) · [首次安装](#第一次用) · [Windows 启动（试用）](#在-windows-上启动) · [Mac 启动](#在-mac-上启动) · [分工具安装说明](ai-attention/references/clients.md) · [非商业许可与署名](#许可与署名)

解压后，在浏览器打开 **ai-attention/先点这里.html** 就能试下面的工作台。图中用的是示例任务，点图片可放大。Mac 双击「开始使用.command」，Windows 双击「start-windows.cmd」。Windows 托盘和真实会议尚未完成实机验证。

![工作台中有六个工位，右侧消息簿把等你回答的事放在新回复前面](docs/workbench.jpg)

## 只用一个 AI，哪些消息要现在回

**「片头要不要留倒计时？」** 这一步在等你选。**「竖版预览已导出」** 只有新回复的信号，余量会列为待核实，不把它算进拍板时间。

点示例里的「只看一个 AI」，再展开「收工检查」。你还会看到已交付的采访逐字稿，建议明天再看。用 Mac 菜单栏可以直接选方案，有足够时间时也能让它半小时后再提醒。

<p align="center">
  <a href="docs/one-ai.png"><img src="docs/one-ai.png" width="350" align="top" alt="只看 Codex，消息簿分开显示一条等你回答和一条新回复"></a>
  <a href="docs/menu-decision.png"><img src="docs/menu-decision.png" width="350" align="top" alt="菜单栏浅色面板可选保留倒计时、直接切正片或稍后 30 分钟"></a>
</p>

## 收工前看哪几件

点开 Mac 菜单栏，或右键点 Windows 系统托盘，就能看到还有几件等你拍板、你大约需要多久、几件建议明天看。Mac 点月亮那行直接看任务和理由。工作台的「收工检查」可回到对应任务或会议。

![收工检查示例，片头等你决定，竖版预览待核实，采访逐字稿建议明天再看](docs/handoff.png)

比如一条简短回答约 1–2 分钟，再审一份短方案约 3–6 分钟，两件加起来约 4–8 分钟。较长的材料、多选项会增加用时。只估你读完和答复的时间，不用填表，不调用模型。推迟和收起提醒都不会把事情算成已完成。

已交付且没有确认要求的部分结果，或来源明确允许延后的事项，可列为明天再看。临期和阻塞项优先。未读、异常和信号不足单列待核实。建议不会自动延期或替你回复。后台任务在服务内存里，退出或更新前先保存。会议可标记「我已处理」，也能撤回。

## 两个 AI 怎么自己开会

**工作台 → 开会 → 来回讨论 → 演示这场讨论**。这次的议题是，怎么拍一段让人关掉声音也能看懂的 AI 会议？

Gemini Neon 提议用片头倒计时举例。Opus 5.5 建议干脆拍它们自己这场会。改完分镜，Opus 又追问，光看次数，谁知道哪句话改了？于是第二版把前后的原话都放进画面。最后，负责人 Codex 把方案交给你决定。中途你可以继续写稿。

<p align="center">
  <a href="docs/meeting-dialogue.png"><img src="docs/meeting-dialogue.png" width="350" align="top" alt="Gemini Neon 提案，Opus 5.5 两轮评审，修改后的分镜交回 Codex"></a>
  <a href="docs/meeting-decision.png"><img src="docs/meeting-decision.png" width="350" align="top" alt="负责人 Codex 汇总后只留一个选择，是否就拍这场会"></a>
</p>

离线演示走两轮预写对白，实际调用 **0 次**。想用自己的材料开会，需要配置 Codex 和 Antigravity，确认模型权限、可用额度和要发送的内容。[真实会议的运行条件](#在-mac-上启动)

到「会议记录」可回看最近 30 份本机档案。会议被打断或汇总没写清楚时，请先核实结果。真实会议需要多来源和相应权限，限定单来源时不会打开历史或发起会议。电脑睡眠可能中断执行。

## 还剩多少额度，什么时候重置

点菜单栏里的「成员」看谁在干活，再到「额度」展开一家。图里的 Codex 有 5 小时和每周两个窗口，Cola 显示月度通用积分。各家的数据以本机能读到的为准。

<p align="center">
  <a href="docs/menu-members.png"><img src="docs/menu-members.png" width="350" align="top" alt="深色成员面板列出进行中的两件事，以及 Codex 和 Cola 的两条新动态"></a>
  <a href="docs/menu-quota.png"><img src="docs/menu-quota.png" width="350" align="top" alt="展开 Codex 查看 5 小时和每周的剩余额度与重置时间，Cola 显示月度通用积分"></a>
</p>

### 先让我把这段写完

点左下角的「专注 45 分钟」。图中从 21:15 到 22:00，蓝点和额度都收起来，两件任务继续跑。专注只管余量自己的提醒，其他应用的弹窗要在各自的设置里调整。

<p align="center">
  <a href="docs/menu-focus.png"><img src="docs/menu-focus.png" width="404" align="top" alt="专注到 22 点，额度和新动态收起，只显示两件正在执行的事"></a>
</p>

## 换个工位，再搭自己的面板

点「换形象」，选一个成员，试试「像素办公室」里的电量兔。想搭自己的面板，回到顶部点「改成我的」，选平时用的工具。这里用 WorkBuddy 演示首次安装。试穿效果刷新后会还原。

<p align="center">
  <a href="docs/wardrobe.png"><img src="docs/wardrobe.png" width="350" align="top" alt="形象图鉴中为 Codex 选择像素办公室里的电量兔"></a>
  <a href="docs/setup-workbuddy.png"><img src="docs/setup-workbuddy.png" width="350" align="top" alt="改成我的面板，选择 WorkBuddy 和首次安装，显示 ZIP 导入路径"></a>
</p>

## 第一次用

1. 从 [Releases](https://github.com/loki2046-mao/ai-attention/releases) 下载附件 **ai-attention.zip**，保留原 ZIP。GitHub 自动生成的 Source code 还套了一层仓库目录，不能直接当作技能包上传。
2. 完整解压，在浏览器打开 `ai-attention/先点这里.html`。图片依赖同一文件夹里的 `assets`，别单独移动网页。
3. 点「只看一个 AI」。片头怎么剪要你做决定，竖版已经导出只是一条新回复。试试换形象、专注和模拟开会，刷新即可还原。
4. 点「改成我的」，选择你平常用的工具。没有装过就选「首次安装」，把生成的话发给助手。想把昵称、颜色、专注时长和额度开关留在个人副本里，选「保存设置」。

5. 想让 WorkBuddy 搭控制台，同时只读 WorkBuddy 的任务，就点「只接一个 AI」，选择 WorkBuddy 并确认范围。换成别的来源也可以。只选一个会在同一账号的新版网页和插件持续生效。旧版不识别这个限制，先退出旧程序。想恢复先前范围，按[接入和撤回说明](ai-attention/references/build-your-tray.md)操作。首次允许多来源时才会自动发现其它客户端。

|你平时用的工具|怎么开始|
|---|---|
|Cola|用当前账号打开解压后的 ai-attention 目录，按页面提示安装。下一轮输入 / 找到 ai-attention。|
|Codex|打开该目录，按提示装到个人技能目录。新会话输入 `$ai-attention`。|
|Antigravity|可与 Codex 共用 `~/.agents/skills/ai-attention`，安装一次即可。新会话点名 ai-attention。|
|WorkBuddy|在「技能 → 添加技能 → 上传技能」选择下载的原 ZIP，在已安装列表启用，再开新对话。|

已经能用这个技能了，直接说下面这段就好。

> 用 ai-attention 带我做一套自己的余量。先判断这台电脑是 Mac 还是 Windows，按系统在本机运行 scripts/start.py，打开完整的离线工作台，带我试一次只看一个 AI。保留原版，在个人副本里把专注时长改成 25 分钟，首页隐藏额度。重开检查设置，告诉我怎么撤回。先不要读取真实会话、安装应用、开会或开自启。

## Windows 和 Mac 共用一份 Skill

先让助手在本机判断系统。初次只演示，保存偏好后再决定是否读取本机数据。Windows 版本正在测试，未完成 Windows 实机验收。

### 在 Windows 上启动

1. 完整解压，双击 `start-windows.cmd`。找不到带 SQLite 的 Python 3.10+ 时仍能看 HTML 示例。不要运行 .command。
2. 点「只看一个 AI」看待决定，再回到终端。按 1 存昵称、主色、时长和首页额度，或回车跳过。先看示例不会访问真实会话。
3. 选择接入时回车结束，或选 1 本机网页、2 本机网页和系统托盘。真实数据以「接入管理」核实结果为准。托盘右键可切换专注或设置登录启动，默认不开自启。需要 Windows 自带 .NET Framework 编译器。没有时网页可以独立用。
4. 只读本机可用索引、日志与缓存。Mac 辅助功能侧栏、Gemini 限额窗口抓取、原对话跳转暂不适用于 Windows。会议另需原生客户端和授权。[详细说明](ai-attention/references/windows.md)

## 在 Mac 上启动

在解压的目录里双击「开始使用.command」。也可以在含 SKILL.md 的目录运行以下命令。

```sh
python3 -I -B scripts/start.py
```

这一步创建或沿用个人副本，默认位置为 `~/Projects/my-yuliang/ai-attention`，打开完整的离线示例。有构建条件时会编译菜单栏。安装、接入本机任务和登录启动分开选择。通用版的菜单栏图标是一副小耳机。手改源码前请保留自己的副本。

- **离线示例**可先在桌面浏览器试用，无须账号或模型。示例数据不代表已连接真实工具。
- **本机工作台**已在 Mac 验证，Windows 为试用版，需要 Python 3.10+ 和 sqlite3。可用来源因应用版本、权限、缓存及时效而异。
- **菜单栏**需要 macOS 14+ 和 Xcode 15+ 对应的 Swift 命令行工具及 SDK。源码在你的 Mac 上构建，采用本地签名，未做开发者公证。遇到系统提示请先核对代码和来源，无需关闭系统安全检查。详见[构建说明](ai-attention/macos/README.md)。
- **进度和额度**按已有权限读取受支持的本机索引、执行日志、缓存和可见侧栏。额度不全时不会推算余额。新回复与待决定分开显示，专注只调整余量自己的提醒。已有桌面对话不由余量接管。
- **后台任务和会议**需另外配置已登录的 Codex 和 Antigravity 命令行及模型访问权限。要派文字任务可选其中一个。上图所示的两轮讨论需要两者配合。示例以 Codex 为负责人，通过反重力调用 Gemini Neon 和 Claude Opus 5.5。真实讨论会消耗订阅额度，也可能产生费用。保持电脑唤醒并联网，结束后到「查看会议」看结论。

## 个人数据和排查

先用示例。接入后，工作台可能显示会话标题和任务状态。录屏前可隐藏标题。真实会议会把议题、附件和讨论上下文交给参与的模型服务，发送前请去掉无关私聊、账号和敏感材料。不要把本机面板网址、个人项目、日志或会话数据库提交到 GitHub。

升级前先保存后台任务结果，完成手上任务后退出旧菜单栏或托盘、关闭原网页。服务空闲约 3 分钟退出。1.8 的设置、撤回记录和个人说明会带到新副本，手改源码留在原目录。以启动器回执为准，收藏新版个人副本里的「先点这里.html」。它始终使用示例。

只看到一张示例卡片时，先确认装的是本页的 Release 附件，目录里有 `scripts/start.py`。请让能在本机执行命令的助手从该目录启动。没看到任务时，先看「接入管理」，区分来源未发现、没有近期记录、已关闭和不可读。遇到同名版本先保留旧文件。

本次在临时目录验证了四种宿主的安装路径和离线启动。没有逐一测试真实账号的图形界面、云端导入或团队策略。反重力共享目录自动发现仍需在实际环境确认。

## 许可与署名

本项目公开源码，按 [PolyForm Noncommercial License 1.0.0](LICENSE) 授权。允许非商业使用、修改和再分发。商用须另获许可。若向别人提供项目的全部或部分内容，包括修改版，请一并提供完整许可或[许可网址](https://polyformproject.org/licenses/noncommercial/1.0.0)，并保留 [NOTICE](NOTICE) 中的署名。

Required Notice: Copyright (c) 2026 Loki. 余量 (ai-attention) by Loki. https://github.com/loki2046-mao/ai-attention

随包工位插图由图像生成工具生成。界面中涉及的第三方产品名称和图标归相应权利人所有。作者自用的小熊猫头像未收录在此通用包中。
