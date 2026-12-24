import AppKit
import ApplicationServices

// Polling is read-only. Explicit --jump only acts on a unique Gemini sidebar match.
let jumping=CommandLine.arguments.contains("--jump")
let target=jumping ? String(data:FileHandle.standardInput.readDataToEndOfFile(),encoding:.utf8) ?? "" : ""
var matches=[AXUIElement]()
func attr(_ el:AXUIElement,_ key:String)->CFTypeRef? {
    var value:CFTypeRef?
    return AXUIElementCopyAttributeValue(el,key as CFString,&value) == .success ? value : nil
}
// Restrict the extra AX traversal to one known usage window of the official app.
// Only numeric fields cross the process boundary. Never return an AX string.
func geminiSample(_ text:String, now:Int) -> [String:Any]? {
    func numbers(_ pattern:String) -> [Double]? {
        guard let re=try? NSRegularExpression(pattern:pattern,options:.caseInsensitive) else{return nil}
        let hits=re.matches(in:text,range:NSRange(text.startIndex...,in:text))
        guard let hit=hits.first,hits.count==1 else{return nil}
        let months=["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]
        var values=[Double]()
        for i in 1..<hit.numberOfRanges {
            guard let r=Range(hit.range(at:i),in:text) else{return nil}
            if let n=Double(text[r]) { values.append(n) }
            else if let month=months.firstIndex(of:text[r].prefix(3).lowercased()){values.append(Double(month+1))}
            else{return nil}
        }
        return values
    }
    // Never let a missing percentage in one section match the following one.
    let span = #"(?:(?!当前用量|每周限额|current usage|weekly limit).){0,180}?"#
    let used = #"(?:已使用\s*([0-9]{1,3}(?:\.[0-9]+)?)\s*%)"#
    let clock = #"([0-9]{1,2}):([0-9]{2})(?![0-9])"#
    let enUsed = span + #"(?<![0-9.])([0-9]{1,3}(?:\.[0-9]+)?)\s*%\s*used"# + span + #"resets?\s*(?:at|:)?\s*"#
    let enClock = clock + #"(?!\s*[ap]m)"#
    let cur = numbers("当前用量"+span+used+span+#"重置时间\s*[：:]\s*"# + clock) ??
        numbers("current usage"+enUsed+enClock)
    let week = numbers("每周限额"+span+used+span+#"重置时间\s*[：:]\s*([0-9]{1,2})月\s*([0-9]{1,2})日?\s*"# + clock) ??
        numbers("weekly limit"+enUsed+#"([a-z]{3,9})\s+([0-9]{1,2}),?\s+(?:at\s+)?"# + enClock)
    guard let cur,cur[0]<=100,cur[1]<24,cur[2]<60,
          let week,week[0]<=100,(1...12).contains(week[1]),(1...31).contains(week[2]),week[3]<24,week[4]<60
    else{return nil}
    let age = numbers(#"更新时间\s*[：:]\s*([0-9]{1,5})\s*分钟前"#)?.first ??
        numbers(#"updated\s*:?\s*([0-9]{1,5})\s*(?:minutes?|mins?)\s*ago"#)?.first
    if text.lowercased().contains("updated") && age==nil && !text.lowercased().contains("just now"){return nil}
    if text.contains("更新时间") && age==nil && !text.contains("刚刚"){return nil}
    return ["time":now-Int(age ?? 0)*60,"current":cur,"week":week]
}
func geminiLimits(_ window:AXUIElement) -> [String:Any]? {
    var labels=[String](), budget=280
    func visit(_ el:AXUIElement,_ depth:Int) {
        guard depth<=15,budget>0 else{return}
        budget-=1
        let role=attr(el,"AXRole") as? String ?? ""
        if ["AXTextArea","AXTextField","AXWebArea","AXOutline","AXToolbar","AXMenuBar"].contains(role){return}
        for key in ["AXValue","AXDescription","AXTitle"] {
            guard let label=attr(el,key) as? String,!label.isEmpty,label.count<=800 else{continue}
            if !labels.contains(label){labels.append(label)}
        }
        for child in attr(el,"AXChildren") as? [AXUIElement] ?? [] {visit(child,depth+1)}
    }
    visit(window,0)
    let text=labels.joined(separator:" ").split(whereSeparator:{$0.isWhitespace}).joined(separator:" ")
    return geminiSample(text,now:Int(Date().timeIntervalSince1970))
}
// A separate, explicit user gesture. A normal status poll never opens an app.
func showLimits() -> AXUIElement? {
    guard AXIsProcessTrusted() else{return nil}
    let id="com.google.GeminiMacOS"
    guard NSWorkspace.shared.urlForApplication(withBundleIdentifier:id) != nil else{return nil}
    let opener=Process()
    opener.executableURL=URL(fileURLWithPath:"/usr/bin/open")
    opener.arguments=["-b",id]
    do{try opener.run();opener.waitUntilExit()} catch{return nil}
    func running()->NSRunningApplication?{NSWorkspace.shared.runningApplications.first{$0.bundleIdentifier?.lowercased()==id.lowercased()}}
    for _ in 0..<20 where running()==nil{Thread.sleep(forTimeInterval:0.12)}
    guard let app=running() else{return nil}
    let root=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root,0.6)
    func name(_ x:AXUIElement)->String {attr(x,"AXTitle") as? String ?? ""}
    func windows()->[AXUIElement] {attr(root,"AXWindows") as? [AXUIElement] ?? []}
    func kids(_ x:AXUIElement)->[AXUIElement]{attr(x,"AXChildren") as? [AXUIElement] ?? []}
    func role(_ x:AXUIElement)->String {attr(x,"AXRole") as? String ?? ""}
    func labels(_ x:AXUIElement)->[String]{["AXTitle","AXDescription","AXHelp"].compactMap{attr(x,$0) as? String}}
    let titles=["用量限额","Usage limits","Usage Limits"]
    func current()->AXUIElement?{
        let matches=windows().filter{titles.contains(name($0))}
        return matches.count==1 ? matches.first:nil
    }
    if let w=current(){_=AXUIElementPerformAction(w,kAXRaiseAction as CFString);return w}
    Thread.sleep(forTimeInterval:0.75)
    guard app.isActive else{return nil}
    let settings=["常规","General","个性化","Personalization","外观","Appearance","快捷键","Keyboard shortcuts","设置","Settings"]
    func preferences()->AXUIElement? {
        let ws=windows().filter{settings.contains(name($0))}
        return ws.count==1 ? ws.first:nil
    }
    if preferences()==nil {
        guard let bar=attr(root,"AXMenuBar"),
            let item=kids(bar as! AXUIElement).first(where:{name($0)=="Gemini"}) else{return nil}
        let prefs=kids(item).flatMap(kids).filter{["设置…","Settings…","Settings...","设置..."].contains(name($0))}
        guard prefs.count==1,AXUIElementPerformAction(prefs[0],kAXPressAction as CFString) == .success else{return nil}
        for _ in 0..<20 where preferences()==nil && current()==nil {Thread.sleep(forTimeInterval:0.1)}
    }
    if let w=current(){return w}
    guard app.isActive,let win=preferences() else{return nil}
    var matches=[AXUIElement](),budget=480
    func walk(_ n:AXUIElement,_ row:AXUIElement?,_ depth:Int) {
        guard budget>0,depth<14,!["AXTextField","AXTextArea","AXWebArea"].contains(role(n)) else{return}
        budget-=1
        let r=role(n)=="AXRow" ? n:row
        if role(n)=="AXUnknown",let r {
            let vals=labels(n)+[attr(n,"AXValue") as? String ?? ""]
            if vals.contains(where:{v in titles.contains(where:v.contains)}) {matches.append(r)}
        }
        for child in kids(n){walk(child,r,depth+1)}
    }
    walk(win,nil,0)
    guard matches.count==1,app.isActive else{return nil}
    _=AXUIElementSetAttributeValue(matches[0],"AXSelected" as CFString,kCFBooleanTrue)
    for _ in 0..<24 where current()==nil {Thread.sleep(forTimeInterval:0.10)}
    return current()
}
if CommandLine.arguments.contains("--gemini-limits") {
    guard let w=showLimits() else{exit(2)}
    for _ in 0..<12 {
        Thread.sleep(forTimeInterval:0.35)
        if let value=geminiLimits(w),let data=try? JSONSerialization.data(withJSONObject:value){
            FileHandle.standardOutput.write(data);exit(0)
        }
    }
    exit(3)
}
func scan(_ name:String)->[String:Any] {
    if CommandLine.arguments.dropFirst().contains(name){return ["status":"已关闭"]}
    guard let app=NSWorkspace.shared.runningApplications.first(where:{$0.bundleURL?.lastPathComponent==name+".app"}) else{return ["status":"未运行"]}
    guard AXIsProcessTrusted() else{return ["status":"未获辅助功能权限"]}
    let root=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root,1.2)
    var hits=[String](), budget=1600, seen=false
    func walk(_ el:AXUIElement,_ depth:Int,_ inside:Bool) {
        if depth>22 || budget<1{return}
        budget-=1
        let role=attr(el,"AXRole") as? String ?? ""
        if ["AXTextArea","AXTextField","AXMenuBar","AXToolbar"].contains(role){return}
        let desc=attr(el,"AXDescription") as? String ?? ""
        if desc=="对话记录" || desc=="问问 Gemini"{return}
        let side=inside || (name=="Gemini" ? role=="AXList" || role=="AXOutline" || desc=="边栏" : desc=="Bot 列表" || desc=="Bot")
        if side {seen=true}
        if side && (role=="AXRow" || role=="AXButton" || role=="AXStaticText") {
            let val=desc.isEmpty ? ((attr(el,"AXTitle") as? String) ?? (attr(el,"AXValue") as? String) ?? "") : desc
            if name=="Gemini" && (val.hasSuffix("，进行中") || val.hasSuffix("，准备就绪")) { hits.append(val)
              if jumping && name=="Gemini" && (val==target+"，进行中" || val==target+"，准备就绪"){matches.append(el)}
            }
            if name=="Grok Bot" && role=="AXButton" && (val.hasSuffix(", 工作中") || val.hasSuffix(", 未读动态")) { hits.append(val) }
            if role != "AXRow" || !val.isEmpty{return}
        }
        for ch in attr(el,"AXChildren") as? [AXUIElement] ?? [] {walk(ch,depth+1,side)}
    }
    var limits:[String:Any]?
    let isGemini = name=="Gemini" && app.bundleIdentifier?.lowercased()=="com.google.geminimacos"
    for _ in 0..<2 {
        let windows=attr(root,"AXWindows") as? [AXUIElement] ?? []
        var usageWindows=[AXUIElement]()
        for window in windows {
            if isGemini,let title=attr(window,"AXTitle") as? String,
               ["用量限额","Usage limits","Usage Limits"].contains(title){
                usageWindows.append(window)
            } else {walk(window,0,false)}
        }
        if !jumping,usageWindows.count==1,limits==nil {
            limits=geminiLimits(usageWindows[0])
        }
        if seen {break}
        Thread.sleep(forTimeInterval:0.15)
    }
    var result:[String:Any]=["status":seen ? "仅可见侧栏" : "侧栏不可读","items":hits]
    if let limits {result["limits"]=limits}
    return result
}
if jumping {
    _=scan("Gemini")
    if matches.count==1 {
        let x=matches[0]
        if AXUIElementPerformAction(x,kAXPressAction as CFString) == .success ||
           ((attr(x,"AXRole") as? String)=="AXRow" && AXUIElementSetAttributeValue(x,"AXSelected" as CFString,kCFBooleanTrue) == .success) {
            print("ok",terminator:"")
        }
    }
    exit(0)
}
let data=try JSONSerialization.data(withJSONObject:["Gemini":scan("Gemini"),"Grok Bot":scan("Grok Bot")])
FileHandle.standardOutput.write(data)
