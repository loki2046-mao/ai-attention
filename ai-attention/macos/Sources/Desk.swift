import Foundation

struct Work: Decodable, Identifiable {
    let app, id, title, state: String
    var ts: Double?
    var at: Double?
    static let dispatchTitle = "按方案发下一轮"
    var needs: Bool?
    var needsKind: String?
    var candidate: Bool?
    var rev: String?
    var route: String?
    var question: String?
    var choices: [String]?
    var answer: String?
    var date: Double { ts ?? at ?? 0 }
    var managed: Bool { rev != nil }
    var identity: String { app + "|" + id }
    var waiting: Bool { needs == true || ["waiting","review"].contains(state) }
    var active: Bool { !waiting && ["starting","running","busy","stopping"].contains(state) }
    var issue: Bool { ["uncertain","stop","failed"].contains(state) || candidate == true }
    var unread: Bool { state == "new" }
    var complete: Bool { state == "completed" || state == "done" }
    var label: String {
        if candidate == true { return "待核实" }
        if waiting {
            if needsKind=="approval" {return "待审批"}
            if needsKind=="input" || state=="waiting" {return "待回答"}
            return "待决定"
        }
        switch state {
        case "new": return app=="Gemini" ? "已就绪" : "新回复"
        case "running","busy": return "进行中"
        case "starting": return "启动中"
        case "stopping": return "正请求中断"
        case "completed","done": return "已结束"
        case "failed": return "未完成"
        case "stop": return "中断或失败"
        case "cancelled": return "已取消"
        case "uncertain": return "待核实"
        case "idle": return "空闲"
        default:return "状态未知"
        }
    }
}

struct Reminder: Decodable, Identifiable {
    let id, app, title, kind, rev: String
    let at, until: Double
    let managed, meeting: Bool
    let needsKind: String?
    var meetingId: String?
    var seen: Bool?
    var expiresAt: Double?
    var destination: String {
        guard meeting else {return "attention"}
        guard let mid=meetingId,mid.range(of: #"^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$"#,options:.regularExpression) != nil else {return "room"}
        return "meeting-"+mid
    }
    func matches(_ w: Work) -> Bool { w.id == id && w.app == app && w.managed == managed }
}
struct HandoffRow: Decodable {
    let app,id,rev,kind,bucket,title,reason: String
    let low,high: Int
    var estimate:String { "约 \(low)–\(high) 分钟" }
}
struct Handoff: Decodable {
    let decisions,low,high,later,verify:Int
    let rows:[HandoffRow]
    var headline:String {
        decisions>0 ? "\(decisions) 件等你拍板 · 约 \(low)–\(high) 分钟" : "暂无明确要你拍板的事"
    }
    var preview:String {
        let names=rows.lazy.filter{$0.bucket=="later"}.prefix(2).map{$0.title}
        return names.joined(separator:"、") + (later>2 ? " 等" : "")
    }
}
struct Ledger: Decodable {
    var handoff:Handoff?
    let queue,changes:[Reminder]
    var unresolved:[Reminder]?
    let focus:Double
}
struct WindowQuota: Decodable, Identifiable {
    let remaining, resetsAt, at: Double
    var id: Double { resetsAt }
    func valid(at now:Double) -> Bool { resetsAt > now && at <= now && now-at < 900 && (0...100).contains(remaining) }
}
struct Usage: Decodable {
    var week, fiveHour:WindowQuota?
    var today, month:Int?
}
struct Board: Decodable {
    let at:Double
    let items, managed:[Work]
    let visible,launch:[String]
    let sources:[String:String]
    let attention:Ledger
    var usage:Usage?
    var quotas:[Provider]?
    var paused:Bool?
    var meetingStage:String?
    var only:String?
    var all:[Work] { managed + items }
    // Do not carry a suggestion across midnight or through a confirmation timeout.
    func handoff(at now:Double) -> Handoff? {
        guard let h=attention.handoff, now>=at-2, now-at<45,
              Calendar.current.isDate(Date(timeIntervalSince1970:at),inSameDayAs:Date(timeIntervalSince1970:now)),
              !(attention.unresolved ?? attention.queue).contains(where:{($0.expiresAt ?? .infinity)<=now}) else {return nil}
        return h
    }
    func alarms(_ now: Double) -> [Reminder] {
        let order=Dictionary((handoff(at:now)?.rows ?? []).enumerated().map{ ($0.element.rev,$0.offset) },uniquingKeysWith:min)
        return attention.queue.filter { $0.kind == "decision" && $0.until <= now && ($0.expiresAt ?? .infinity)>now }.sorted {
            let a=order[$0.rev] ?? Int.max, b=order[$1.rev] ?? Int.max
            return a==b ? $0.at<$1.at : a<b
        }
    }
    var limited:[String] {
        sources.filter { entry in
            (only==entry.key && ["未发现","暂无","已关闭","未检测到","无记录"].contains {entry.value.contains($0)}) || ["未获","不可读","已过期"].contains { entry.value.contains($0) }
        }.map(\.key).sorted()
    }
    var active:[Work] { all.filter(\.active) }
    func current(_ job:Work) -> Bool {
        managed.contains { $0.identity == job.identity && $0.rev == job.rev && $0.state == job.state && job.rev != nil }
    }
    func activities(_ now:Double) -> [Work] {
        let queued=attention.queue
        return all.filter { w in
            if w.waiting || w.issue { return false }
            if w.active || w.unread || (w.managed && w.state=="cancelled" && now-w.date<180) { return true }
            if w.complete && !queued.contains(where: { $0.matches(w) }) {
                return w.managed || attention.changes.contains{ $0.matches(w) && $0.kind=="done" }
            }
            return false
        }.sorted { a,b in
            let priority:(Work)->Int = { $0.active ? 0 : $0.unread ? 1 : 2 }
            return priority(a)==priority(b) ? a.date>b.date : priority(a)<priority(b)
        }
    }
    func memberRows(_ name:String) -> [Work] {
        func rank(_ w:Work) -> Int {
            if w.waiting { return 0 }
            if w.active { return 1 }
            if w.unread { return 2 }
            if w.issue { return 3 }
            return 4
        }
        return all.filter { $0.app == name }.sorted { a,b in
            if rank(a) != rank(b) { return rank(a) < rank(b) }
            return a.date == b.date ? a.id < b.id : a.date > b.date
        }
    }
    var teams:[String] {
        let names=Set(visible+all.map(\.app))
        let pending=Set(all.filter(\.waiting).map(\.app)),busy=Set(active.map(\.app)),unread=Set(all.filter(\.unread).map(\.app))
        func rank(_ name:String)->Int { pending.contains(name) ? 0 : busy.contains(name) ? 1 : unread.contains(name) ? 2 : 3 }
        return names.sorted { a,b in rank(a)==rank(b) ? a<b : rank(a)<rank(b) }
    }
}

func shortTime(_ ts:Double, now:Double) -> String {
    guard ts > 0 else { return "侧栏" }
    let minutes=max(0,Int((now-ts)/60))
    if minutes < 1 {return "刚刚"}
    if minutes < 60 {return "\(minutes) 分钟前"}
    return "\(minutes/60) 小时前"
}
func timeText(_ ts:Double, day:Bool=false)->String{
    let f=DateFormatter(); f.locale=Locale(identifier:"zh_CN")
    f.dateFormat=day ? "M月d日 HH:mm" : "HH:mm"
    return f.string(from:Date(timeIntervalSince1970:ts))
}
