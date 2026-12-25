# 双端试用包验收

在原包运行 python3 -I -B ai-attention/scripts/selfcheck.py。Windows 可直接在解压目录运行 start-windows.cmd check。在 Windows 上才会编译托盘，测试不会启动图标或更改登录项。另用 node tests/browser.cjs 核验离线页，两种模拟平台各 12 个组合。需要本地已有 Playwright 和 Chrome，可用 PLAYWRIGHT_PATH 指定模块。平台模拟不能代替真机验收。

手动验收：在 Windows 原生环境双击 start-windows.cmd，输入中文昵称、主色和 25 分钟，重开后核对。明确同意后选 2，查看右下角耳机，双击应打开同一工作台；右键启动专注、结束专注，核对网页变化。登录启动默认关闭，另行同意后才测试启用、重登、取消。仅在有本机账号和授权的情况下核对可读来源，真会议另确认费用、模型和材料。

设计依据：复用 [WinForms NotifyIcon](https://learn.microsoft.com/en-us/dotnet/api/system.windows.forms.notifyicon.contextmenustrip) 和 Windows .NET Framework 编译器，参照 [WinForms 项目](https://github.com/dotnet/winforms) 与 [许可证](https://github.com/dotnet/winforms/blob/main/LICENSE.TXT)。比较过 [pystray](https://pypi.org/project/pystray/)，后者需另装 Python 图形依赖。采用系统已有的 API，未复制第三方源码。Windows 编译器缺失时保留本机网页路径。
