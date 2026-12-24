import Foundation

struct QuotaBucket:Decodable {
    let label,unit:String
    let value,at:Double
    let resetsAt,expiresAt:Double?
    let stale:Bool
    func valid(_ now:Double)->Bool{
        value>=0 && (unit != "%" || value<=100) && at>0 && now>=at &&
          (resetsAt ?? .infinity)>now && (expiresAt ?? .infinity)>now
    }
    func historical(_ now:Double)->Bool{stale || now-at>=900}
    var amount:String {
        let digits = unit=="%" ? 1:2
        if value>0 && value<0.1 && unit=="%" {return "<0.1%"}
        return value.formatted(.number.precision(.fractionLength(0...digits)))+(unit=="%" ? "%":" "+unit)
    }
    var short:String {
        label.replacingOccurrences(of:" 组 · ", with:" ").replacingOccurrences(of:"5 小时",with:"5h").replacingOccurrences(of:"周额度",with:"周")
    }
}
struct Provider:Decodable,Identifiable {
    let app,source,note:String
    let items:[QuotaBucket]
    var id:String{app}
    func buckets(_ now:Double)->[QuotaBucket]{ items.filter{$0.valid(now)} }
    func tightest(_ now:Double)->QuotaBucket?{
        let valid=buckets(now)
        let current=valid.filter{!$0.historical(now)}
        let group=current.isEmpty ? valid:current
        return group.filter{$0.unit=="%"}.min{$0.value<$1.value} ?? group.first{$0.value>0} ?? group.first
    }
}
extension Board {
    private func rawBalances(_ now:Double)->[Provider] {
        if let quotas {return quotas}
        guard let usage else{return []}
        // Older services only supplied Codex windows.
        var items:[QuotaBucket]=[]
        for (name,window) in [("周额度",usage.week),("5 小时",usage.fiveHour)]{
            if let w=window,w.valid(at:now){items.append(QuotaBucket(label:name,unit:"%",value:w.remaining,at:w.at,resetsAt:w.resetsAt,expiresAt:nil,stale:false))}
        }
        if items.isEmpty{return []}
        return [Provider(app:"Codex",source:"Codex Pulse",note:"本机记录，未核对账号",items:items)]
    }
    // Both surfaces use the same order. Keep unlike units out of the percentage ranking.
    func balances(_ now:Double)->[Provider] {
        func priority(_ p:Provider)->Double {
            guard let b=p.tightest(now) else{return 400}
            if b.historical(now){return 300}
            return b.unit=="%" ? b.value:150
        }
        return rawBalances(now).enumerated().sorted {a,b in
            let x=priority(a.element),y=priority(b.element)
            return x==y ? a.offset<b.offset : x<y
        }.map{$0.element}
    }
    func highlights(_ now:Double)->[Provider] {
        let ordered=balances(now)
        let live=ordered.filter{$0.tightest(now)?.historical(now)==false}
        if !live.isEmpty {return Array(live.prefix(4))}
        return Array(ordered.prefix(3))
    }
}

// Freeze only identities while reading. Values and age still reflect every refresh.
struct QuotaListState {
    private var order:[String]=[]
    private(set) var expanded:Set<String>=[]
    mutating func enter(_ providers:[Provider], showing app:String?=nil) {
        order=providers.map(\.app)
        expanded=[]
        if let app,order.contains(app){ expanded.insert(app) }
    }
    mutating func toggle(_ app:String) {
        if !expanded.insert(app).inserted { expanded.remove(app) }
    }
    func rows(_ ranked:[Provider])->[Provider] {
        let existing = order.compactMap { id in ranked.first{ $0.app == id } }
        return existing + ranked.filter{ !order.contains($0.app) }
    }
}
