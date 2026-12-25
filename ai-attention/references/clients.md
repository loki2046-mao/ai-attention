# 在你常用的工具里打开余量

只选你用的那一个。先确认来源可信，保留下载的 ZIP。已经在技能里看见并能调用 ai-attention，直接跳到「带我做一次」。想先看看，完整解压，在 ai-attention 文件夹双击「先点这里.html」。用浏览器打开，图片与页面要放在原来的位置。点「改成我的」，选择你用的工具，再选择安装、开始或保存设置，复制对应的文字即可。

Windows 原生环境先看 [Windows 路径](windows.md)。下文 python3 -I -B 在 Windows 换成 py -3 -I -B -X utf8 或已核实的 python -I -B -X utf8。Mac 使用原命令。

## 初次安装

- **WorkBuddy**　打开「技能 → 添加技能 → 上传技能」，选择原始 ZIP，在已安装列表核对并启用 ai-attention。新开对话，选这个技能。只把 ZIP 当聊天附件，无法保证技能持久安装。已导入就不用再复制文件。
- **Cola**　用当前账号在本机打开解压后的 ai-attention 文件夹，让 Cola 用当前账号安装。下一轮用 / 查找或点名 ai-attention。若当前环境没有提供 COLA_ACCOUNT_DIR，不猜账号目录。回到本机已选账号的会话再试，或者先从解压目录直接体验。
- **Codex**　打开解压后的 ai-attention 文件夹，在本机安装到个人共享技能目录。新开对话输入 $ai-attention，确认能选中「余量」。
- **Antigravity**　打开同一个文件夹，让它安装到个人共享技能目录。已用 Codex 装到共享目录就不用再装。重新打开本机会话，点名 ai-attention，确认加载的是这一份。

## 带我做一次

直接发这句给你选的工具。

> 用 ai-attention 带我做自己的余量。先运行包里的 scripts/start.py，打开完整的离线工作台，带我试一次只看一个 AI。告诉我生成在哪儿、哪一步还没做。先别读我的会话、开会、安装应用或设自启。

看见工位和「改成我的」，点「只看一个 AI」。分清新回复和等你做决定的事。试一下写稿专注 25 分钟、首页隐藏额度。预览只在这一页生效，把「保存设置」的文字发回去，重开个人副本核对。想看自己的进度，再明确说「接入这台电脑，先核对我在用的那个来源」。给出新回复、待决定和缺少数据的区别，别用示例冒充接入。

## 给执行助手的检查步骤

1. 仅在用户本机和已核实来源的解压目录中操作。识别到本技能就直接执行 SKILL.md 的首次使用步骤。没有本机执行权限、只有云端或附件预览时，不向远端账号安装，不说已经启动。给出本机解压后的文件入口。
2. 需要检查注册时，在有 SKILL.md 和 scripts 的原包目录运行 `python3 -I -B scripts/hosts.py --check codex`。最后一个词按需替换为 `cola`、`codex`、`antigravity` 或 `workbuddy`。只在用户明确要求安装 Skill、且还未安装时，将 `--check` 换为 `--install`。WorkBuddy 优先用上面的上传入口。脚本仅对照文件内容，不代替客户端启用、授权和调用验证。
3. Codex 和 Antigravity 默认共用 `~/.agents/skills/ai-attention/`，Cola 使用 `$COLA_ACCOUNT_DIR/skills/ai-attention/`，WorkBuddy 本机目录为 `~/.workbuddy/skills/ai-attention/`。不能把只有 SKILL.md 的文件夹当作完整安装。旧目录冲突时保留原件，从新包直接运行，不删除用户修改。升级前核对旧副本的自定义源码，支持的旧版只迁移设置、撤销记录和个人说明。告知新旧实际位置。
4. 运行 `python3 -I -B scripts/start.py`。若未出现工位，先检查是不是开了旧的 preview.py、在 ZIP 内预览，或只复制了一张 HTML。按 [动手指引](build-your-tray.md) 检查实际输出，不自行降低系统安全设置。
5. 完整本机版按 Mac 验证。个人副本需要 Python 3.10+ 和 sqlite3，菜单栏还需要 macOS 14+ 和对应 Swift 工具链。Windows 走试用版引导，其他系统先用离线网页。支持装入 Skill 的工具与能读取本机任务的来源分开核对。真实来回讨论另需配置本机 codex、agy、相应模型的访问资格和调用授权。只有一个 AI 也能试工作台，未获同意不运行真实会议。
