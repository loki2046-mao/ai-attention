#!/bin/zsh -f
# Launch from Finder or Terminal. Never parse a path out of the progress messages.
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
unset YULIANG_BUILD_DIR YULIANG_NAME YULIANG_ACCENT YULIANG_HIDE_QUOTA
interactive_session=0
if [[ -t 0 && -t 1 ]]; then interactive_session=1; fi
offline_page="$PWD/先点这里.html"
fallback() {
    print -r -- "无需安装即可试用。离线示例在 $offline_page"
    if (( interactive_session )) && [[ -f "$offline_page" ]]; then
        /usr/bin/open "$offline_page" || print -r -- '请双击同目录的「先点这里.html」。'
    fi
}
stop_here() {
    if (( interactive_session )); then
        read -r '?按回车键结束。' || true
    fi
    exit "$1"
}
project="$HOME/Projects/my-yuliang/ai-attention"
if [[ -f .yuliang-workshop.json ]]; then project="$PWD"; fi
if (( $# )); then
    if [[ $# != 2 || "$1" != --project || "$2" != /* ]]; then
        print -u2 -r -- '请直接双击，或使用 --project 指定个人项目的绝对路径。'
        exit 1
    fi
    project="$2"
fi
python_bin=''
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
    "$HOME/.local/bin/python3" /opt/local/bin/python3 /usr/bin/python3; do
    [[ -f "$py" && -x "$py" ]] || continue
    if [[ "$py" == /usr/bin/python3 ]]; then
        /usr/bin/xcode-select -p >/dev/null 2>&1 || continue
    fi
    "$py" -I -S -B -c 'import sqlite3, sys; sys.exit(sys.version_info < (3,10))' >/dev/null 2>&1 || continue
    python_bin="$py"
    break
done
if [[ -z "$python_bin" ]]; then
    print -r -- '本机工作台需要带 sqlite3 的 Python 3.10+。可从 python.org/downloads/macos/ 安装后重新双击。'
    fallback
    stop_here 1
fi
scratch=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/yuliang.XXXXXXXX")
trap '/bin/rm -f "$scratch/path" "$scratch/web"; /bin/rmdir "$scratch" 2>/dev/null || true' EXIT
run_start() {
    "$python_bin" -I -B scripts/start.py --project "$project" "$@"
}
print -r -- '先准备独立副本、离线示例和菜单栏。首次编译可能需要几分钟。这一步不读取 AI 任务、不安装应用。'
receipt="$scratch/path"
built=0
if run_start --no-open --project-file "$receipt"; then
    built=1
else
    result=$?
    if (( result != 2 )); then
        fallback
        print -r -- '请按上面的提示核对项目和解压内容。原有文件已保留。'
        stop_here "$result"
    fi
    print -r -- '只用网页不需要编译。要用菜单栏，需 macOS 14+ 和 Xcode 15+ 对应的命令行工具。缺少工具时可自行在终端运行 xcode-select --install。'
    receipt="$scratch/web"
    run_start --no-open --no-build --project-file "$receipt" || { fallback; stop_here 2; }
fi
# Only permit the exact project or a strictly increasing chain of sibling
# upgrades. Match the literal base before removing any version-like suffix.
valid_project_path() {
    local candidate="$1" base="${project:A}" suffix
    for suffix in -v5 -v4 -v3 -v2 -console; do
        [[ "$candidate" != "$base" ]] || return 0
        candidate="${candidate%"$suffix"}"
    done
    [[ "$candidate" == "$base" ]]
}
if [[ ! -f "$receipt" || -L "$receipt" ]] || ! IFS= read -r resolved < "$receipt" ||
   ! valid_project_path "$resolved" ||
   [[ "$resolved" != /* || "${resolved:A}" != "$resolved" ||
      ! -f "$resolved/.yuliang-workshop.json" || ! -f "$resolved/scripts/start.py" ||
      ! -f "$resolved/assets/index.html" ]]; then
    print -r -- '无法确认本次生成的个人项目。已跳过本机接入和安装。'
    stop_here 1
fi
project="$resolved"
if (( ! interactive_session )); then
    print -r -- '自动运行仅准备示例和构建。请双击「开始使用.command」选择是否接入或安装。'
    if (( built )); then exit 0; else exit 2; fi
fi
print -r -- ''
print -r -- '回车或 0　只看离线示例，不读取本机任务'
print -r -- '1　选来源后读取状态、标题和可用额度，只打开网页'
if (( built )); then
    print -r -- '2　选来源后读取，并安装、启动菜单栏'
    print -r -- '3　只安装菜单栏，暂不启动。以后打开时会读取本机状态'
    print -r -- "安装位置为 $HOME/Applications/余量.app。不会设置登录启动或覆盖同名应用。"
fi
print -r -- '本机版按已有权限读取支持的 AI 索引、日志、缓存和可见侧栏，显示状态、会话标题与可用的额度快照。'
print -r -- '无需 Codex 或 agy。这里不发起模型任务，不修改系统权限。'
IFS= read -r 'choice?请选择并按回车键。' || exit 0
case "$choice" in
    0|'')
        run_start --no-build || { fallback; stop_here 1; }
        exit 0 ;;
    1) ;;
    2|3) if (( ! built )); then print -r -- '菜单栏尚未构建，已跳过。'; exit 2; fi ;;
    *) print -r -- '未选择接入或安装，已退出。'; exit 0 ;;
esac
scope=()
if [[ "$choice" == 1 || "$choice" == 2 ]]; then
    print -r -- '1 Codex　2 Cola　3 Antigravity　4 WorkBuddy　5 Gemini　6 Grok Bot'
    print -r -- '只选一项会持续限制这台电脑上的新版余量，包括菜单栏与托盘，并停用会议。旧版不识别此限制，请先等任务结束并退出旧服务。'
    print -r -- '恢复首次限定前的来源需另行确认，再在个人副本运行 python3 -I -B scripts/start.py --live --restore-sources --no-build。'
    IFS= read -r 'source_choice?输入编号同意读取这一项。0 同意沿用已有范围（首次默认多来源），回车仅看示例。' || exit 0
    sources=(Codex Cola Antigravity WorkBuddy Gemini 'Grok Bot')
    case "$source_choice" in
        [1-6]) scope=(--only "${sources[$source_choice]}") ;;
        0) ;;
        *) run_start --no-build || stop_here 1; exit 0 ;;
    esac
    if [[ "$choice" == 1 ]]; then
        run_start --live --no-build "${scope[@]}" || stop_here $?
        exit 0
    fi
fi
app="$project/macos/build/余量.app"
installer="$project/macos/install.sh"
if [[ ! -f "$installer" || "${installer:A}" != "$installer" ||
      ! -d "$app" || "${app:A}" != "$app" || ! -x "$app/Contents/MacOS/YuLiangTray" ]] ||
   ! /usr/bin/cmp -s "$app/Contents/Resources/skill/assets/index.html" "$project/assets/index.html"; then
    print -r -- '未找到本次核验过的菜单栏，请重新双击「开始使用.command」。'
    stop_here 1
fi
if [[ "$choice" == 2 ]]; then
    run_start --live --no-build --no-open "${scope[@]}" || stop_here $?
fi
/bin/zsh -f "$installer" || stop_here $?
if [[ "$choice" == 2 ]]; then
    /usr/bin/open "$HOME/Applications/余量.app" || stop_here 1
fi
