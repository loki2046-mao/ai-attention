# 双端试用包验收

在原包运行 python3 -I -B ai-attention/scripts/selfcheck.py。Windows 可直接在解压目录运行 start-windows.cmd check。在 Windows 上才会编译托盘，测试不会启动图标或更改登录项。另用 node tests/browser.cjs 核验离线页，两种模拟平台各 12 个组合。需要本地已有 Playwright 和 Chrome，可用 PLAYWRIGHT_PATH 指定模块。平台模拟不能代替真机验收。

手动验收：在 Windows 原生环境双击 start-windows.cmd，输入中文昵称、主色和 25 分钟，重开后核对。明确同意后选 2，查看右下角耳机，双击应打开同一工作台；右键启动专注、结束专注，核对网页变化。登录启动默认关闭，另行同意后才测试启用、重登、取消。仅在有本机账号和授权的情况下核对可读来源，真会议另确认费用、模型和材料。

设计依据：复用 [WinForms NotifyIcon](https://learn.microsoft.com/en-us/dotnet/api/system.windows.forms.notifyicon.contextmenustrip) 和 Windows .NET Framework 编译器，参照 [WinForms 项目](https://github.com/dotnet/winforms) 与 [许可证](https://github.com/dotnet/winforms/blob/main/LICENSE.TXT)。比较过 [pystray](https://pypi.org/project/pystray/)，后者需另装 Python 图形依赖。采用系统已有的 API，未复制第三方源码。Windows 编译器缺失时保留本机网页路径。

## 1.9 候选版开发回归

所有自动测试仅使用临时用户、合成任务和本机回环。浏览器测试需已有 Chrome 与 Playwright，PLAYWRIGHT_PATH 可指定已有的包路径。不连接真实模型。请勿以个人工作目录作为验收输入。

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
python3 -I -B tests/scope.py
python3 -I -B tests/journey.py
python3 -I -B ai-attention/scripts/selfcheck.py
python3 -I -B ai-attention/scripts/rehearse.py
node tests/browser.cjs
node tests/handoff.cjs
node tests/meeting.cjs
node tests/release.cjs
```

- journey.py 需要本仓库包含 0556ff0、418020e、d17323c 和 2caf6b5 历史。支持从旧的个人副本恢复设置、撤回记录与说明，对手改文件检查保留行为。
- scope.py 会在真实读取函数设置测试替身，核对单来源、禁用、恢复、冲突、无效参数、旧服务和历史会议。test_panel_lifecycle.py 用合成时钟与本机 HTTP 请求核对过期。
- handoff.cjs 可选传入完整解压后的「先点这里.html」路径。release.cjs 可选传入完整解压后的 ai-attention 文件夹，测试临时个人副本与模拟 WorkBuddy 索引。QA_SHOTS 可指定已存在的截图输出目录。
- macOS 在本机额外运行 `python3 -I -B ai-attention/macos/test.py --loopback`。仅临时目录装包，不打开用户的菜单栏，不改登录项。Windows 原生托盘仍需在相应系统上编译和实测。
- 修改资产、示例或脚本后先刷新分发页，核对改动后打包。打包将检查白名单和主说明正文字节数，详细操作移入 references 后要保留主入口指引。

```sh
python3 -I -B -c "import sys;sys.path.insert(0,'ai-attention/scripts');import studio;(studio.ROOT/'先点这里.html').write_text(studio.render(linked_art=True),encoding='utf8')"
python3 -B tests/package.py /path/to/new-release-folder
```

打包仅在本地生成 ZIP，默认不向外发布。
