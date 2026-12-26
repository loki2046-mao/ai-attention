import SwiftUI
import AppKit

// Override only this popover, never NSApp or the user's system appearance.
enum TrayAppearance: String, CaseIterable {
    case light, dark, system
    static let preference = "trayAppearance"
    static func saved(in defaults: UserDefaults = .standard) -> Self {
        defaults.string(forKey: preference).flatMap(Self.init(rawValue:)) ?? .dark
    }
    var label: String {
        switch self { case .light: "浅色"; case .dark: "深色"; case .system: "跟随系统" }
    }
    var icon: String {
        switch self { case .light: "sun.max.fill"; case .dark: "moon.stars.fill"; case .system: "circle.lefthalf.filled" }
    }
    var appearance: NSAppearance? {
        switch self {
        case .light: NSAppearance(named: .aqua)
        case .dark: NSAppearance(named: .darkAqua)
        case .system: nil
        }
    }
}

// A 3xx from a stale loopback endpoint must never lead to an external request.
private final class LocalOnly: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

final class Tray: NSObject, NSApplicationDelegate, NSPopoverDelegate, ObservableObject {
    let item = NSStatusBar.system.statusItem(withLength:28)
    let pop = NSPopover()
    @Published var board: Board?
    @Published var jobs:[Work] = []
    @Published var now=Date().timeIntervalSince1970
    @Published var problem="正在读取本机状态"
    @Published var hidden = UserDefaults.standard.bool(forKey:"maskTitles")
    @Published var working=false
    @Published var feedback=""
    @Published var tab=1
    @Published private(set) var trayAppearance = TrayAppearance.saved()
    func chooseAppearance(_ mode: TrayAppearance) {
        guard mode != trayAppearance else { return }
        trayAppearance = mode
        pop.appearance = mode.appearance
        UserDefaults.standard.set(mode.rawValue, forKey: TrayAppearance.preference)
    }
    var homeTab=1
    func selectTab(_ i:Int){
        tab=i
        if i<2 {
            homeTab=i
            UserDefaults.standard.set(i==0 ? "activity":"members",forKey:"homeTab")
        }
        expanded=nil;confirm=nil
    }
    @Published var expanded:String?
    @Published var confirm:String?
    @Published var refresh=false
    var url: URL?, pending:String?, process:Process?
    var suspended=false
    var loading=false,launching=false,needsRefresh=false,failures=0
    var retryTimer: Timer?, noticeTimer: Timer?, clock:Timer?
    var generation=0
    let session:URLSession = {
        let c=URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest=16; c.timeoutIntervalForResource=21
        c.connectionProxyDictionary=[:]
        c.httpShouldSetCookies = false
        return URLSession(configuration:c, delegate:LocalOnly(), delegateQueue:nil)
    }()
    var fresh: Bool { problem.isEmpty && now-(board?.at ?? 0) < 45 }
    var focus: Bool { (board?.attention.focus ?? 0) > now }
    var showActions: Bool { fresh && !working }
    func badge(){
        guard let b=item.button else{return}
        let n=board?.alarms(now).count ?? 0
        let allDecisions=board?.attention.unresolved?.filter{$0.kind=="decision"}.count ?? n
        let status:String
        if !fresh { status=problem.isEmpty ? "读数待更新":problem }
        else if focus { status="专注中" }
        else if let h=board?.handoff(at:now) { status=h.headline+" · 建议明天看 \(h.later) 件" }
        else if board?.attention.handoff != nil { status="正在更新" }
        else { status="\(board?.active.count ?? 0) 运行 · \(allDecisions) 待决定" }
        b.image=Brand.badge(22,waiting:fresh && !focus && n>0,quiet:fresh && focus)
        b.toolTip=Brand.name+" · "+status
        b.setAccessibilityLabel(Brand.name)
        b.setAccessibilityValue(status)
    }
    func applicationDidFinishLaunching(_ n:Notification) {
        item.autosaveName="YuLiangMenu"
        homeTab=UserDefaults.standard.string(forKey:"homeTab")=="activity" ? 0:1
        tab=homeTab
        item.button?.target=self;item.button?.action = #selector(toggleMenu)
        pop.delegate=self
        pop.behavior = .transient
        pop.animates = !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        pop.contentSize=NSSize(width:390,height:520)
        badge()
        NSWorkspace.shared.notificationCenter.addObserver(self,selector:#selector(wake),name:NSWorkspace.didWakeNotification,object:nil)
        connect()
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool {
        if !pop.isShown {toggleMenu()}
        return true
    }
    @objc func wake(){now=Date().timeIntervalSince1970;badge();retry()}
    @objc func toggleMenu(){
        if pop.isShown {pop.performClose(nil);return}
        guard let b=item.button else{return}
        now=Date().timeIntervalSince1970
        let height=min(665, (b.window?.screen?.visibleFrame.height ?? 750)-42)
        let controller=NSHostingController(rootView:Canopy(tray:self,limit:height))
        controller.sizingOptions=[]
        pop.contentViewController=controller
        pop.contentSize=NSSize(width:390,height:min(505,height))
        pop.appearance = trayAppearance.appearance
        pop.show(relativeTo:b.bounds,of:b,preferredEdge:.minY)
        b.highlight(true)
        pop.contentViewController?.view.window?.makeKey()
        DispatchQueue.main.asyncAfter(deadline:.now()+0.20) { [weak self] in
            self?.pop.contentViewController?.view.window?.makeFirstResponder(nil)
        }
        clock=Timer.scheduledTimer(withTimeInterval:5,repeats:true){[weak self] _ in
            guard let self else{return};self.now=Date().timeIntervalSince1970
            if !self.fresh { self.badge() }
        }
        retry()
    }
    func fit(_ height: CGFloat, cap:CGFloat) {
        let h=min(cap,max(228,ceil(height)))
        if abs(pop.contentSize.height-h)>1 {pop.contentSize=NSSize(width:390,height:h)}
    }
    func popoverDidClose(_ note:Notification) {
        item.button?.highlight(false);clock?.invalidate();clock=nil
        confirm=nil;expanded=nil;tab=homeTab;jobs=[];feedback=""
        pop.contentViewController=nil
    }
    func schedule(_ seconds:TimeInterval){
        retryTimer?.invalidate()
        retryTimer=Timer.scheduledTimer(withTimeInterval:seconds,repeats:false){[weak self] _ in self?.retry()}
    }
    func failed(_ msg:String, retry:Bool=true) {
        if !retry{suspended=true;generation+=1;board=nil;jobs=[];expanded=nil;retryTimer?.invalidate();needsRefresh=false}
        loading=false;refresh=false;failures+=1;pending=nil;confirm=nil;problem=msg
        url=nil
        badge()
        guard retry else{return}
        schedule([2.0,5.0,15.0,30.0][min(failures-1,3)])
    }
    func connect() {
        guard !launching && !loading else { return }
        launching = true
        let panel = Process(), out = Pipe()
        guard let launcher = Bundle.main.url(forResource:"launch-panel", withExtension:"zsh") else {
            launching = false; failed("菜单栏组件不完整，请重新构建"); return
        }
        panel.executableURL = URL(fileURLWithPath: "/bin/zsh")
        panel.arguments = ["-f",launcher.path]
        panel.standardInput = FileHandle.nullDevice
        panel.standardOutput = out
        panel.standardError = FileHandle.nullDevice
        do { try panel.run() } catch {
            launching = false; failed("未能启动，请检查应用包"); return
        }
        process = panel
        // No blocking reads on the event loop. A new owner stays alive, a reused owner exits 20.
        DispatchQueue.global(qos:.utility).async {
            let raw = out.fileHandleForReading.availableData
            let str = String(data: raw,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines) ?? ""
            DispatchQueue.main.async {
                self.launching = false
                guard str.range(of: #"^http://127\.0\.0\.1:[1-9][0-9]{0,4}/[A-Za-z0-9_-]{32}$"#, options:.regularExpression) != nil,
                      let address = URL(string:str), let port = address.port, port <= 65535 else {
                    let reasons=["NEEDS_PYTHON":"需要 Python 3.10 或更新版本",
                                   "INVALID_SOURCES":"来源设置无法读取，请先修复",
                                   "SERVICE_MISMATCH":"旧工作台仍在运行，请完成任务后退出旧版"]
                    self.failed(reasons[str] ?? "本机面板暂无响应",retry:reasons[str]==nil); return
                }
                self.url = address
                self.poll()
            }
        }
    }
    func retry(manual:Bool=false) {
        if manual{suspended=false}
        guard !suspended else{return}
        guard !loading && !launching else{needsRefresh=true;return}
        retryTimer?.invalidate()
        if url==nil {connect()} else {poll()}
    }
    func open(_ section:String) {
        pending=hidden ? "private-"+section:section;retry(manual:true)
    }
    func poll() {
        guard let u=url,!loading else{return}
        loading=true
        session.dataTask(with:u.appendingPathComponent("data")){ data,r,_ in
            let snapshot=data.flatMap{try? JSONDecoder().decode(Board.self,from:$0)}
            DispatchQueue.main.async {
                if (r as? HTTPURLResponse)?.statusCode==409 {
                    self.failed("工作台或读取范围已变，请检查设置后重开",retry:false);return
                }
                guard let d=snapshot,(r as? HTTPURLResponse)?.statusCode==200 else {self.failed("暂时无法刷新");return}
                self.loading=false;self.refresh=false;self.failures=0
                self.problem="";self.now=Date().timeIntervalSince1970
                self.board=d;self.badge()
                if let selected=self.expanded,let row=d.managed.first(where:{$0.identity==selected}),self.feedback.hasPrefix("已提交"){
                    switch row.state{
                    case "cancelled":self.notice("已确认取消")
                    case "uncertain","failed":self.notice("任务状态待核实")
                    case "completed":self.notice("已收到完成回执")
                    case "running":self.feedback=""
                    default:break
                    }
                }
                self.generation+=1
                let version=self.generation
                if self.pop.isShown && !d.managed.isEmpty && !self.hidden {
                    self.session.dataTask(with:u.appendingPathComponent("seats")) { data,response,_ in
                        let rows=data.flatMap{try? JSONDecoder().decode([Work].self,from:$0)}
                        DispatchQueue.main.async {
                            if version==self.generation && self.pop.isShown && !self.hidden {
                                self.jobs=(response as? HTTPURLResponse)?.statusCode==200 ? (rows ?? []).filter{d.current($0)} : []
                                if let confirm=self.confirm,!self.jobs.contains(where:{$0.rev==confirm}){self.confirm=nil}
                            }
                        }
                    }.resume()
                }else{self.jobs=[]}
                if let s=self.pending {
                    self.pending=nil
                    if let target=URL(string:u.absoluteString+(s.isEmpty ? "" : "#"+s)) {
                        self.pop.performClose(nil);NSWorkspace.shared.open(target)
                    }
                }
                let fast=self.pop.isShown && d.managed.contains(where:{$0.active})
                self.schedule(self.needsRefresh ? 0.3 : fast ? 2 : self.pop.isShown ? 6 : 15)
                self.needsRefresh=false
            }
        }.resume()
    }
    func notice(_ t:String){
        noticeTimer?.invalidate()
        feedback=t
        noticeTimer=Timer.scheduledTimer(withTimeInterval:3.6,repeats:false){[weak self] _ in self?.feedback=""}
    }
    func privacy(){
        hidden.toggle();jobs=[];confirm=nil;expanded=nil
        UserDefaults.standard.set(hidden,forKey:"maskTitles")
        if !hidden {retry()}
    }
    func post(_ path:String, _ body:[String:Any],success:String){
        guard let u=url,let port=u.port,showActions else{return}
        if path=="limits" {notice("正在打开 Gemini 用量限额")}
        if path=="seats" { feedback="" }
        working=true;confirm=nil
        var req=URLRequest(url:u.appendingPathComponent(path))
        req.httpMethod="POST"
        req.setValue("application/json",forHTTPHeaderField:"Content-Type")
        req.setValue("http://127.0.0.1:\(port)",forHTTPHeaderField:"Origin")
        req.httpBody=try? JSONSerialization.data(withJSONObject:body)
        session.dataTask(with:req){ data,r,_ in
            let code=(r as? HTTPURLResponse)?.statusCode
            let reply=String(data:data ?? Data(),encoding:.utf8) ?? ""
            DispatchQueue.main.async {
                self.working=false
                if code==400 {self.notice("状态已变化，正在核对")}
                else if path=="seats" && code==202 && reply==body["id"] as? String {
                    self.jobs.removeAll{$0.id==reply}
                    self.expanded=self.board?.managed.first(where:{$0.id==reply})?.identity
                    self.tab=0
                    self.notice(success)
                    self.needsRefresh=true
                }else if path=="attention" && code==204 {
                    if body["cmd"] as? String == "later"{self.tab=2}
                    if body["cmd"] as? String == "undo"{self.tab=self.homeTab}
                    if !["focus","return"].contains(body["cmd"] as? String ?? ""){self.notice(success)}
                }
                else if path=="limits" {self.notice(code==204 ? success:"可在 Gemini 设置中打开「用量限额」")}
                else if path=="jump" && code==200 {self.notice(reply)}
                else {self.notice("未收到回执，请先核对状态")}
                self.retry()
            }
        }.resume()
    }
    func job(_ row: Work)->Work? {
        guard !hidden else{return nil}
        return jobs.first{ $0.identity==row.identity && $0.rev==row.rev && board?.current($0)==true }
    }
    func act(_ task:Work,_ op:Any) {
        guard job(task) != nil,showActions,let rev=task.rev else{return}
        if (op as? String)=="stop" && confirm != rev {confirm=rev;return}
        post("seats",["id":task.id,"rev":rev,"op":op],success:(op as? String)=="stop" ? "已提交取消请求，等待回执":"已提交，正在核对结果")
    }
    func reminder(_ r:Reminder,_ action:String) {
        guard board?.attention.queue.contains(where:{$0.rev==r.rev})==true else{return}
        post("attention",["cmd":action,"rev":r.rev],success:action=="later" ? "已延后 30 分钟，可在待查里恢复":action=="undo" ? "已恢复提醒":"已收起这条提醒")
    }
    func jump(_ w:Work) {
        guard !w.managed,!hidden,board?.launch.contains(w.app)==true else{return}
        post("jump",["id":w.id,"app":w.app],success:"")
    }
}
