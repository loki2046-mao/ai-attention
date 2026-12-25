using System;
using System.Diagnostics;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Text;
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
    readonly ToolStripMenuItem status, login;
    bool loading, closed;
    string Command { get {return "\"" + Application.ExecutablePath + "\"";} }
    ToolStripMenuItem Add(string label, EventHandler fn) {
        var item = new ToolStripMenuItem(label);
        if(fn != null) item.Click += fn;
        menu.Items.Add(item);
        return item;
    }
    void Entry(string name, string route) {Add(name, delegate { Call(route); });}
    void CheckLogin(bool toggle) {
        try {
            using(var k=Registry.CurrentUser.OpenSubKey(RunKey,toggle)) {
                string old=k==null ? null : k.GetValue(Key) as string;
                login.Enabled = old==null || old==Command;
                login.Checked = old==Command;
                login.Text = login.Enabled ? "登录时打开" : "另一份余量已设置自启";
                if(toggle && login.Enabled) {
                    if(old==Command) k.DeleteValue(Key);
                    else if(Command.Length<=260) {
                        using(var w=Registry.CurrentUser.CreateSubKey(RunKey)) w.SetValue(Key, Command);
                    } else MessageBox.Show("路径太长，未开启登录启动。");
                }
            }
            if(toggle) CheckLogin(false);
        } catch(Exception) {login.Enabled=false; login.Text="无法访问登录设置";}
    }
    string Run(string action) {
        var info=new ProcessStartInfo(Python,"-I -B -X utf8 scripts/winhost.py "+action);
        info.WorkingDirectory=Folder;
        info.UseShellExecute=false; info.RedirectStandardOutput=true;
        info.StandardOutputEncoding=Encoding.UTF8; info.CreateNoWindow=true;
        using(var child=Process.Start(info)) {
            if(!child.WaitForExit(40000)) {child.Kill();throw new TimeoutException();}
            if(child.ExitCode!=0) throw new Exception();
            return child.StandardOutput.ReadToEnd().Trim();
        }
    }
    async void Call(string action) {
        bool refresh=action=="summary";
        if(closed || (refresh && loading))return;
        if(refresh) loading=true;
        try {
            string text=await Task.Run(()=>Run(action));
            if(closed)return;
            if(refresh) {status.Text=text; icon.Text=Title+" · "+text;}
            else if(action=="focus" || action=="return") Call("summary");
        } catch(Exception) {
            if(!closed) {status.Text="连接未确认 · 请重新打开工作台";icon.Text=Title+" · 未连接";}
        } finally {if(refresh)loading=false;}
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
        Entry("打开工作台","open"); Entry("等我决定","attention"); Entry("查看额度","usage");
        menu.Items.Add(new ToolStripSeparator());
        Entry("专注 "+/*MINUTES*/+" 分钟","focus"); Entry("结束专注","return");
        Entry("会议室","room"); Entry("换形象","looks"); Entry("接入管理","manage");
        menu.Items.Add(new ToolStripSeparator());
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
    [STAThread] static void Main() {
        bool first;
        using(var singleton=new Mutex(true,@"Local\YuLiangAttentionTray",out first)) {
            if(!first){MessageBox.Show("余量已经在通知区域运行。");return;}
            Application.EnableVisualStyles();Application.Run(new YuLiang());
        }
    }
}
