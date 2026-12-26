using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Threading;
using System.Threading.Tasks;

class YuLiang : ApplicationContext {
    const string Python = /*PYTHON*/, Folder = /*ROOT*/, Title = /*NAME*/;
    const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    const string Key = "YuLiangAttention";
    readonly NotifyIcon icon = new NotifyIcon();
    readonly ContextMenuStrip menu = new ContextMenuStrip();
    readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    readonly ToolStripMenuItem status, login, retry, hold;
    bool loading, closed, paused, rebuild;
    int failures, generation;
    string Command { get {return "\"" + Application.ExecutablePath + "\"";} }
    ToolStripMenuItem Add(string label, EventHandler fn) {
        var item = new ToolStripMenuItem(label);
        if(fn != null) item.Click += fn;
        menu.Items.Add(item);
        return item;
    }
    void Entry(string name, string route) {Add(name, delegate { Call(route); });}
    enum Login { Off, Current, Previous, Other }
    static Login State(object value, string command) {
        if(value==null)return Login.Off;
        var old=value as string;
        if(old==null)return Login.Other;
        if(String.Equals(old,command,StringComparison.OrdinalIgnoreCase))return Login.Current;
        // Only our quoted, single executable in this exact build directory.
        // No command arguments, environment expansion or other project folders.
        var folder=Path.GetDirectoryName(command.Trim('"'));
        string pattern="\\A\""+Regex.Escape(folder+"\\")+"YuLiang-[0-9a-f]{12}\\.exe\"\\z";
        return Regex.IsMatch(old,pattern,RegexOptions.IgnoreCase|RegexOptions.CultureInvariant) ? Login.Previous : Login.Other;
    }
    static object ReadLogin(RegistryKey k) {
        if(k==null)return null;
        foreach(string name in k.GetValueNames()) {
            if(!String.Equals(name,Key,StringComparison.OrdinalIgnoreCase))continue;
            if(k.GetValueKind(Key)!=RegistryValueKind.String)return new object();
            return k.GetValue(Key,new object(),RegistryValueOptions.DoNotExpandEnvironmentNames);
        }
        return null;
    }
    void CheckLogin(bool toggle) {
        try {
            object old;
            using(var k=Registry.CurrentUser.OpenSubKey(RunKey)) old=ReadLogin(k);
            var state=State(old,Command);
            login.Enabled=state!=Login.Other && (!rebuild || state==Login.Current);
            login.Checked=state==Login.Current;
            login.Text=state==Login.Other ? "登录项被占用，原设置已保留" :
                       state==Login.Previous ? "将旧版登录启动切换到此版本…" : "登录时打开";
            if(!toggle || !login.Enabled)return;
            if(state!=Login.Current && Command.Length>260) {MessageBox.Show("路径太长，未开启登录启动。");return;}
            if(state==Login.Previous && MessageBox.Show("下次登录改为启动当前托盘？此副本的旧版将不再自动启动。","余量",
                MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
            using(var w=Registry.CurrentUser.CreateSubKey(RunKey)) {
                if(!Object.Equals(old,ReadLogin(w))) MessageBox.Show("登录设置刚刚变更，已保留。请重新查看。");
                else if(state==Login.Current) w.DeleteValue(Key);
                else w.SetValue(Key,Command,RegistryValueKind.String);
            }
            CheckLogin(false);
        } catch(Exception) {login.Enabled=false; login.Text="无法访问登录设置";}
    }
    class BridgeError : Exception {
        public int Code;
        public BridgeError(int code) {Code=code;}
    }
    string Run(string action) {
        var info=new ProcessStartInfo(Python,"-I -B -X utf8 scripts/winhost.py "+action+" \""+Path.GetFileName(Application.ExecutablePath)+"\"");
        info.WorkingDirectory=Folder;
        info.UseShellExecute=false; info.RedirectStandardOutput=true;
        info.StandardOutputEncoding=Encoding.UTF8; info.CreateNoWindow=true;
        using(var child=Process.Start(info)) {
            var output=child.StandardOutput.ReadToEndAsync();
            if(!child.WaitForExit(40000)) {child.Kill();throw new TimeoutException();}
            if(child.ExitCode!=0) throw new BridgeError(child.ExitCode);
            return output.Result.Trim();
        }
    }
    void Message(string text) {
        status.Text=text;
        string tip=Title+" · "+text;
        icon.Text=tip.Length<=63 ? tip : text;
    }
    void Pause(string reason) {
        generation++; paused=true; timer.Stop();
        hold.Visible=false; retry.Visible=true;
        Message(reason);
    }
    void Retry() {
        if(closed || loading)return;
        generation++; paused=false; failures=0;
        retry.Visible=false; hold.Visible=true;
        Message("正在核对本机状态…");
        timer.Interval=15000; timer.Start(); Call("summary");
    }
    async void Call(string action) {
        bool refresh=action=="summary";
        if(closed || (refresh && loading))return;
        if(paused) {
            if(!refresh) MessageBox.Show(status.Text+(rebuild ? "。" : "。请先右键选择「重试连接」。"));
            return;
        }
        int started=generation;
        if(refresh) {loading=true; retry.Enabled=false;}
        try {
            string text=await Task.Run(()=>Run(action));
            if(closed || started!=generation)return;
            if(refresh) {failures=0; Message(text);}
            else if(action=="focus" || action=="return") Call("summary");
        } catch(Exception ex) {
            if(closed || started!=generation)return;
            var error=ex as BridgeError;
            int code=error==null ? 0 : error.Code;
            if(code==44) {rebuild=true; Pause("设置已变化 · 请退出并重新构建托盘");}
            else if(code==43) Pause("读取范围不一致 · 请核对来源设置后重试");
            else if(code==42) Pause("工作台未确认 · 请检查旧版或服务后重试");
            else if(!refresh) Pause("操作结果未确认 · 请重试连接并查看状态");
            else if(++failures>=3) Pause("连接暂停 · 请检查本机服务后重试");
            else Message("本机暂未连接 · 稍后自动核对");
        } finally {if(refresh){loading=false; if(!closed)retry.Enabled=true;}}
    }
    [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr handle);
    static Icon Headphones() {
        using(var bmp=new Bitmap(32,32))
        using(var g=Graphics.FromImage(bmp))
        using(var band=new Pen(Color.White,3))
        using(var pad=new SolidBrush(Color.FromArgb(132,255,219))) {
            g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            g.FillEllipse(Brushes.MidnightBlue,0,0,32,32);
            g.DrawArc(band,6,6,20,21,180,180);
            g.FillRectangle(pad,5,15,6,10);
            g.FillRectangle(pad,21,15,6,10);
            IntPtr handle=bmp.GetHicon();
            try {using(var raw=Icon.FromHandle(handle))return (Icon)raw.Clone();}
            finally {DestroyIcon(handle);}
        }
    }
    YuLiang() {
        status=Add("正在核对本机状态…",null); status.Enabled=false;
        Entry("打开工作台","open"); Entry("收工","handoff"); Entry("等我决定","attention"); Entry("查看额度","usage");
        menu.Items.Add(new ToolStripSeparator());
        Entry("专注 "+/*MINUTES*/+" 分钟","focus"); Entry("结束专注","return");
        Entry("会议室","room"); Entry("换形象","looks"); Entry("接入管理","manage");
        menu.Items.Add(new ToolStripSeparator());
        hold=Add("暂停托盘刷新",delegate {Pause("已暂停刷新 · 现有任务继续");});
        retry=Add("重试连接",delegate {Retry();}); retry.Visible=false;
        login=Add("登录时打开",delegate { CheckLogin(true); });
        menu.Opening+=delegate {CheckLogin(false);};
        Add("退出托盘",delegate {ExitThread();});
        icon.Icon=Headphones(); icon.ContextMenuStrip=menu;
        icon.Text=Title;icon.DoubleClick+=delegate {Call("open");};icon.Visible=true;
        timer.Interval=500;
        timer.Tick+=delegate {timer.Interval=15000;Call("summary");};
        timer.Start();
    }
    protected override void ExitThreadCore() {
        closed=true;timer.Dispose();icon.Visible=false;icon.Icon.Dispose();icon.Dispose();menu.Dispose();base.ExitThreadCore();
    }
    static int SelfCheck() {
        // Pure classifier tests, no registry handles, UI, Python or user data.
        const string current="\"C:\\中文 项目\\windows-build\\YuLiang-000000000001.exe\"";
        string old=current.Replace("000000000001","0123456789ab");
        return State(null,current)==Login.Off && State(current,current)==Login.Current &&
            State(old,current)==Login.Previous && State(old+" -x",current)==Login.Other &&
            State(old.Replace("项目","副本"),current)==Login.Other &&
            State(old.Replace("ab.exe","zz.exe"),current)==Login.Other &&
            State(123,current)==Login.Other ? 0 : 1;
    }
    [STAThread] static int Main(string[] args) {
        if(args.Length==1 && args[0]=="--self-check")return SelfCheck();
        bool first;
        using(var singleton=new Mutex(true,@"Local\YuLiangAttentionTray",out first)) {
            if(!first){MessageBox.Show("余量已在通知区域运行。切换版本请先退出旧托盘，再打开新版。");return 0;}
            Application.EnableVisualStyles();Application.Run(new YuLiang());
        }
        return 0;
    }
}
