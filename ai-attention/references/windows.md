# Windows · 从空白到自己的余量

在本机 PowerShell，用完整解压的 ai-attention 根目录。不能执行命令时直接给用户可点击的 start-windows.cmd，说明哪些步骤尚未完成。双击后先看示例，回车保留设置，接入时回车退出、1 打开真实网页、2 同时启动托盘。缺 Python 仍可双击「先点这里.html」。不要关闭系统安全功能或申请管理员权限。

1. 确认本机。运行 `py -3 -I -B -X utf8 -c "import sys,sqlite3;print(sys.platform,sys.version_info[:2])"`，需 win32、3.10+。若没有 py，以下命令的 py -3 改用 python，检查相同条件。不要拿 WSL 的路径读用户本机。安装位置和启用方法见 [四种工具](clients.md)，已能用就跳过安装。
2. 运行 `py -3 -I -B -X utf8 scripts/start.py`。指给用户看实际副本位置（默认 %USERPROFILE%/Projects/my-yuliang/ai-attention）和示例页面。点「只看一个 AI」，区分新回复和待决定。没打开就给输出里的 HTML 文件路径。不要生成另一张示意页面。
3. 让用户选想改的一项，或在「改成我的」试好后复制「保存设置」指令。切换到打印出的个人副本，再按真实偏好传参。例如 `py -3 -I -B -X utf8 scripts/workshop.py change --name "我的工位" --minutes 30 --accent "#205BC5" --hide-quota`，只传用户需要的选项，昵称只当数据。运行 workshop.py show 和 start.py 重开核对。回退用 workshop.py undo 后重开。个人规则放 references/my-version.md。涉及手改源码先核对差异，不覆盖。
4. 尚未同意时只问是否读取本机支持的任务状态、标题及可用额度。已明确就继续。在个人副本执行 `py -3 -I -B -X utf8 scripts/start.py --live`。核对「接入管理」中实际有记录的来源和时间。不要外发标题、账号和本机面板链接。只看到示例、未发现、读不到、无近期记录要分别说明。没有记录时先用 scripts/demo.py 验证离线流程，不编造任务。已有窗口不能接管。
5. 想要托盘再执行相同命令加 --tray。仅检查构建用 start.py --build-tray。使用系统 .NET Framework 4.x 的 csc.exe，缺少时继续网页。右下角隐藏图标中双击打开、右键看待决定、额度、专注、会议室和接入管理。请用户实际点一次专注再结束，验证网页同步。登录启动默认关闭，只有本人选择才切换。退出图标不会停止在途任务。更新前先取消旧托盘自启并退出，重建后再按意愿开启。卸载前取消登录启动，退出后保留个人设置和数据，按本人要求移除生成的 windows-build。
6. 会议可先运行 `py -3 -I -B -X utf8 scripts/rehearse.py` 排练。真开会前用 scripts/doctor.py 检查可执行文件，另核登录、模型资格、费用与材料授权。支持 PATH 下的 codex.exe、agy.exe，或标准 npm Codex 加 node.exe。不把对话交给 cmd 脚本。材料只发给已同意的参会方。

Windows 为试用版。按用户目录中的 Codex、Cola、WorkBuddy、反重力索引和 AppData 中可用缓存读取，客户端版本、权限和写入位置可能不同。未实现 Mac 辅助功能侧栏、Gemini 限额窗口抓取和原对话跳转。缺额度不显示为零。专注仅控制余量自己的提醒。

## 如果卡住

从原始解压目录运行 `py -3 -I -B -X utf8 scripts/selfcheck.py`。这会用临时用户目录和假任务，检查四种安装路径、改设置、两轮离线排练、托盘编译、本机网页、状态和专注。自检不启动图标、不写登录项、不会实际安装到当前用户。只报告通过的项目和失败阶段，别外发带路径的报错。没有编译器时仍可单独使用网页。Windows 实机还需点开托盘、切换一次专注、退出并重开，对照真实任务才能确认接入。
