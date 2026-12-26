import SwiftUI
import AppKit

private let onDuty = Brand.badge(100)
private let focusIcon = Brand.badge(100, quiet: true)
private let symbolNames=["Codex":"ChatGPT","Grok Bot":"Grok Bot","Antigravity":"Antigravity","Gemini":"Gemini","Cola":"Cola","WorkBuddy":"WorkBuddy","豆包工作":"DoubaoWork","ZCode":"ZCode","Cursor":"Cursor","Claude Code":"Claude","OpenCode":"OpenCode","CodeBuddy":"CodeBuddy"]
private var icons:[String:NSImage]=[:]
private func icon(_ name:String) ->NSImage?{
    if let image=icons[name]{return image}
    guard let app=symbolNames[name] else{return nil}
    let file="/Applications/"+app+".app"
    guard FileManager.default.fileExists(atPath:file) else{return nil}
    let image=NSWorkspace.shared.icon(forFile:file)
    icons[name]=image
    return image
}
private struct Icon:View{
    let name:String
    var size:CGFloat=35
    var body:some View{
        if let image=icon(name){
            Image(nsImage:image).resizable().interpolation(.high).scaledToFit().frame(width:size,height:size)
        }else{
            Image(systemName:name=="会议室" ? "person.2.fill":"terminal.fill").font(.system(size:14)).foregroundStyle(.secondary)
              .frame(width:size-6,height:size-6).background(Color.secondary.opacity(0.1),in:RoundedRectangle(cornerRadius:8)).frame(width:size,height:size)
        }
    }
}
private extension Color {
    init(_ rgb:UInt32){self.init(red:Double((rgb>>16)&255)/255,green:Double((rgb>>8)&255)/255,blue:Double(rgb&255)/255)}
}
private struct SoftPress:ButtonStyle {
    @Environment(\.accessibilityReduceMotion) var reduce
    func makeBody(configuration:Configuration) -> some View {
        configuration.label.contentShape(Rectangle()).opacity(configuration.isPressed ? 0.7:1)
            .scaleEffect(configuration.isPressed && !reduce ? 0.972:1)
            .animation(reduce ? nil:.easeOut(duration:0.12),value:configuration.isPressed)
    }
}
private struct Hover:ViewModifier {
    @State var inside=false
    func body(content:Content)->some View{
        content.background(Color.primary.opacity(inside ? 0.055:0),in:RoundedRectangle(cornerRadius:12))
            .onHover{inside=$0}
    }
}
private struct SizeKey:PreferenceKey{
    static var defaultValue:CGFloat=0
    static func reduce(value:inout CGFloat,nextValue:()->CGFloat){value+=nextValue()}
}
private struct Beat:View {
    var color:Color
    @Environment(\.accessibilityReduceMotion) var reduce
    var body:some View{
        TimelineView(.animation(minimumInterval:1/15,paused:reduce)){ clock in
            HStack(spacing:1.5){
                ForEach(0..<4,id:\.self){idx in
                    let phase=clock.date.timeIntervalSinceReferenceDate*4.6+Double(idx)*1.48
                    Capsule().fill(color).frame(width:2.4,height:reduce ? [5,12,9,6][idx] : 4+abs(sin(phase))*8)
                }
            }.frame(width:15,height:14)
        }.accessibilityHidden(true)
    }
}

struct Canopy:View {
    @ObservedObject var tray:Tray
    @StateObject private var login = LoginControl()
    let limit:CGFloat
    @Environment(\.colorScheme) var theme
    @Environment(\.accessibilityReduceMotion) var reduce
    @Namespace var tabs
    @State private var fullProposal=false
    @State private var extra=false
    @State private var quotaListState=QuotaListState()
    @State private var questionIndex=0
    @State private var member=""
    @State private var allRows=false
    @State private var details=false
    @State private var showScope=false
    @State private var peek=false
    @State private var expandHandoff=false
    private var d:Board?{tray.board}
    private var dark:Bool{theme == .dark}
    private var paper:Color{dark ? Color(0x202221):Color(0xf7f9fc)}
    private var tile:Color{dark ? Color(0x303230):.white}
    private var ink:Color{dark ? Color(0xf5f4ed):Color(0x1a2333)}
    private var soft:Color{dark ? Color(0xb3b6b1):Color(0x596679)}
    private var mint:Color{Color(nsColor:Brand.ink(dark:dark))}
    private var amber:Color{dark ? Color(0xffb372):Color(0xaa4b15)}
    private var blue:Color{dark ? Color(0x9dbfff):Color(0x3469bc)}
    private var animation:Animation?{reduce ? nil:.spring(response:0.29,dampingFraction:0.88)}
    private var asks:[Reminder]{d?.alarms(tray.now) ?? []}
    private var later:[Reminder]{d?.attention.queue.filter{$0.until>tray.now} ?? []}
    private var issues:[Reminder]{d?.attention.queue.filter{$0.kind=="stop" && $0.until<=tray.now} ?? []}
    private var candidates:[Work]{d?.items.filter{$0.candidate==true} ?? []}
    private var active:Int{d?.active.count ?? 0}
    private var replies:Int{d?.all.filter(\.unread).count ?? 0}
    private var silenced:[Reminder]{d?.attention.unresolved?.filter{$0.seen==true} ?? []}
    private var attentionCount:Int{issues.count+later.count+candidates.count+silenced.count}
    private var heading:String{
        if !tray.fresh {return d==nil ? "正在读取状态":"读数待更新"}
        if tray.tab==3 {return "各家剩余额度"}
        if tray.focus {return "专注中 · "+timeText(d?.attention.focus ?? 0)+" 结束"}
        if let h=d?.handoff(at:tray.now) {
            if h.decisions>0 {return h.headline}
            if d?.all.isEmpty==true && h.rows.isEmpty { return "暂无可核对的任务" }
            if active>0 {return "0 件等你拍板 · \(active) 个进行中"}
            return h.headline
        }
        if d?.attention.handoff != nil {return "正在更新待办"}
        if !asks.isEmpty {return active>0 ? "\(active) 个进行中 · \(asks.count) 个待决定":"有 \(asks.count) 件事等你决定"}
        if !issues.isEmpty {return "\(issues.count) 条记录待查"}
        if !later.isEmpty || !silenced.isEmpty {return "\(later.count+silenced.count) 件已推迟或收起提醒"}
        if active>0 {return "\(active) 个进行中"+(replies>0 ? " · \(replies) 条新动态":"")}
        if replies>0 {return "\(replies) 条新动态"}
        if !(d?.limited.isEmpty ?? true) {return "部分状态待核实"}
        return "暂无待决定事项"
    }
    private var card: Reminder? {
        guard tray.fresh, (!tray.focus || peek), tray.tab != 3, asks.indices.contains(questionIndex) else {return nil}
        return asks[questionIndex]
    }
    private func visibleRows(_ rows:[Work])->[Work] {
        rows.filter { w in
            if let c=card, c.matches(w){return false}
            return !tray.focus || w.active || w.waiting
        }
    }
    private func names(_ d:Board)->[String]{
        d.teams.filter { key in
            if tray.focus || card?.app==key {return !visibleRows(d.memberRows(key)).isEmpty}
            return true
        }
    }

    var body:some View {
        VStack(spacing:0) {
            ScrollView(.vertical,showsIndicators:tray.tab==3) {
                VStack(spacing:0){
                    hero
                    if !tray.fresh {offline}
                    if tray.fresh, !tray.focus, tray.tab != 3, let h=d?.handoff(at:tray.now) {
                        handoffBar(h)
                    }
                    if card != nil {questionBlock.padding(.horizontal,14).padding(.bottom,10)}
                    if tray.focus && !peek {
                        VStack(spacing:9){
                            Text("提醒和额度已收起，结束后再看。").font(.system(size:13)).foregroundStyle(soft)
                            Button("临时查看进度"){peek=true;tray.tab=1}.foregroundStyle(blue)
                        }.padding(.vertical,18)
                    } else if let d {
                        if tray.focus {Button("收起进度"){peek=false;tray.tab=tray.homeTab}.foregroundStyle(blue).padding(.bottom,6)}
                        switcher(d)
                        VStack(spacing:0){
                            switch tray.tab {
                            case 1: teams(d)
                            case 2: archive(d)
                            case 3: quotaList(d)
                            default: timeline(d)
                            }
                        }.padding(.horizontal,11).padding(.top,6).padding(.bottom,4)
                    }else{ProgressView().controlSize(.small).padding(.vertical,24)}
                }.fixedSize(horizontal:false,vertical:true)
                 .background(GeometryReader{g in Color.clear.preference(key:SizeKey.self,value:g.size.height)})
            }.scrollBounceBehavior(.basedOnSize)
            if let d, !Brand.hideQuota, tray.fresh, tray.tab != 3, !tray.focus, !d.balances(tray.now).isEmpty {
                strip(d)
                    .fixedSize(horizontal:false,vertical:true)
                    .background(GeometryReader{g in Color.clear.preference(key:SizeKey.self,value:g.size.height)})
            } else if d != nil, tray.tab==3, !tray.focus || peek {
                Button("用量明细与 Token 统计 ↗"){tray.open("usage")}
                    .foregroundStyle(soft).font(.system(size:12)).frame(height:34).padding(.bottom,7)
                    .background(GeometryReader{g in Color.clear.preference(key:SizeKey.self,value:g.size.height)})
            }
            footer.frame(height:59)
        }.onPreferenceChange(SizeKey.self){h in
            if h>0 {DispatchQueue.main.async {tray.fit(h+59,cap:limit)}}
        }.frame(width:390).frame(maxHeight:.infinity,alignment:.top)
        .foregroundStyle(ink).font(.system(size:13)).background(paper).clipShape(RoundedRectangle(cornerRadius:20,style:.continuous))
        .buttonStyle(SoftPress())
        .onChange(of:tray.focus){_,_ in expandHandoff=false;peek=false;member="";tray.expanded=nil;tray.confirm=nil;tray.tab=tray.homeTab}
        .onChange(of:tray.hidden){_,_ in expandHandoff=false;fullProposal=false;member=""}
        .onChange(of:asks.map(\.rev)){_,_ in questionIndex=0;fullProposal=false}
        .onReceive(NotificationCenter.default.publisher(for: NSMenu.didBeginTrackingNotification)) { _ in login.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in login.refresh() }
        .animation(animation,value:tray.feedback)
        .animation(animation,value:tray.focus)
        .animation(animation,value:asks.map(\.rev))
    }

    private var hero:some View{
        let tint=tray.focus ? (dark ? Color(0x453862):Color(0xdad5ff)) : (dark ? Color(0x604125):Color(0xb6e2ff))
        return ZStack(alignment:.topLeading){
            LinearGradient(colors:[tint.opacity(0.30),tint.opacity(0.88)],startPoint:.leading,endPoint:.trailing)
            RadialGradient(colors:[Color.white.opacity(dark ? 0.09:0.6),.clear],center:UnitPoint(x:0.82,y:0.55),startRadius:4,endRadius:88)
            ForEach(0..<2,id:\.self){i in
                Ellipse().stroke(.white.opacity(dark ? 0.12:0.55),lineWidth:0.8)
                    .frame(width:CGFloat(138+i*22),height:CGFloat(78+i*22)).rotationEffect(.degrees(-28)).offset(x:CGFloat(248-i*11),y:CGFloat(12-i*10))
            }
            Image(nsImage:tray.focus ? focusIcon:onDuty).resizable().interpolation(.high)
               .frame(width:73,height:73).shadow(color:Color(0x6b330c).opacity(0.1),radius:6,y:3)
               .offset(x:290,y:0).id(tray.focus).transition(.opacity).accessibilityHidden(true)
            VStack(alignment:.leading,spacing:2){
                Button {withAnimation(animation){showScope.toggle()}} label:{
                    HStack(spacing:5){
                        Circle().fill(!tray.fresh ? amber:mint).frame(width:5.5,height:5.5)
                        Text(Brand.name).lineLimit(1).font(.system(size:11.5,weight:.semibold))
                        if let d {Text(timeText(d.at)+" 更新").font(.system(size:11,weight:.medium)).monospacedDigit().foregroundStyle(soft)}
                        if !(d?.limited.isEmpty ?? true){Image(systemName:"exclamationmark.triangle").font(.system(size:10)).foregroundStyle(amber)}
                        Image(systemName:showScope ? "chevron.up":"chevron.down").font(.system(size:8,weight:.medium)).foregroundStyle(soft)
                    }.frame(height:20)
                }.help("查看任务来源与更新时间")
                Text(tray.feedback.isEmpty ? heading:tray.feedback)
                    .font(.system(size:tray.feedback.isEmpty ? 18.5:15,weight:.semibold,design:.rounded)).tracking(-0.35)
                    .lineLimit(1).minimumScaleFactor(0.76).frame(height:26).contentTransition(.opacity)
            }.frame(width:247,alignment:.leading).padding(.leading,20).padding(.top,10)
        }.frame(width:390,height:81,alignment:.topLeading).clipped()
        .overlay(alignment:.bottom){
            Rectangle().fill(paper).frame(height:12).clipShape(UnevenRoundedRectangle(topLeadingRadius:16,topTrailingRadius:16))
        }
    }
    private func handoffBar(_ h:Handoff)->some View {
        VStack(alignment:.leading,spacing:0){
            Button {
                withAnimation(animation){ expandHandoff.toggle() }
            } label:{
                VStack(alignment:.leading,spacing:6){
                    HStack(spacing:6){
                        Image(systemName:"moon.stars.fill").foregroundStyle(blue)
                        Text(h.later>0 ? "建议明天看 \(h.later) 件":"暂无建议留到明天的事")
                            .fontWeight(.semibold).foregroundStyle(ink)
                        Spacer(minLength:2)
                        if h.verify>0 {
                            Text("\(h.verify) 待核实").foregroundStyle(amber)
                        } else if active>0 && h.decisions>0 {
                            Text("\(active) 进行中")
                        }
                        Image(systemName:expandHandoff ? "chevron.up":"chevron.down").font(.system(size:10,weight:.semibold))
                    }.monospacedDigit().lineLimit(1).minimumScaleFactor(0.82)
                    if !expandHandoff && h.later>0 && !tray.hidden {
                        Text(h.preview).lineLimit(1).truncationMode(.tail)
                    }
                }.foregroundStyle(soft).padding(.horizontal,12).padding(.vertical,9)
            }.help("展开查看每件事的预计用时和建议依据")
            if expandHandoff {
                Divider().padding(.horizontal,12)
                VStack(alignment:.leading,spacing:10) {
                    Text("只估你读完和答复的时间。已收起、稍后提醒的决定也算在内。")
                        .font(.system(size:11.5)).foregroundStyle(soft).fixedSize(horizontal:false,vertical:true)
                    if tray.hidden {
                        Button("显示任务与估时依据"){tray.privacy()}.foregroundStyle(blue)
                    } else {
                        ForEach(["now","later","check"],id:\.self){bucket in
                            let rows=h.rows.filter{$0.bucket==bucket}
                            if !rows.isEmpty {
                                handoffGroup(rows,bucket)
                            }
                        }
                    }
                    Button("去工作台查看详情 ↗"){tray.open("handoff")}.foregroundStyle(blue)
                }.padding(12)
            }
        }.font(.system(size:12.5)).background(tile,in:RoundedRectangle(cornerRadius:13))
         .padding(.horizontal,14).padding(.bottom,9)
    }
    private func handoffGroup(_ rows:[HandoffRow],_ bucket:String)->some View {
        VStack(alignment:.leading,spacing:7){
            Text(bucket=="now" ? "先看这些":bucket=="later" ? "建议明天看":"待核实 · 未计入用时")
                .foregroundStyle(bucket=="now" ? mint:bucket=="later" ? blue:amber).fontWeight(.semibold)
            ForEach(rows.indices,id:\.self){i in
                let row=rows[i]
                VStack(alignment:.leading,spacing:3) {
                    HStack(alignment:.firstTextBaseline,spacing:4){
                        Text(row.title).lineLimit(2).foregroundStyle(ink)
                        Spacer(minLength:2)
                        if row.kind=="decision" {
                            Text(row.estimate).monospacedDigit().fixedSize().foregroundStyle(mint)
                        }
                    }
                    let end=(d?.attention.unresolved ?? []).first(where:{$0.rev==row.rev})?.expiresAt
                    Text(row.app+" · "+(end.map{timeText($0)+" 前确认 · "} ?? "")+row.reason.replacingOccurrences(of:"限时 · ",with:"")).font(.system(size:11.5)).foregroundStyle(soft)
                }.fixedSize(horizontal:false,vertical:true)
            }
        }
    }
    private var offline:some View {
        HStack {Text(tray.problem.isEmpty ? "读数已过期":tray.problem).foregroundStyle(soft)
            Spacer();Button("重新检查"){tray.retry(manual:true)}.disabled(tray.loading)
        }.font(.system(size:12)).padding(.horizontal,20).padding(.vertical,9)
    }
    @ViewBuilder private var questionBlock:some View{
        let r=asks[min(questionIndex,asks.count-1)]
        let work=d?.all.first(where:{r.matches($0)})
        let job=work.flatMap{tray.job($0)}
        VStack(alignment:.leading,spacing:9){
            HStack(spacing:7){
                Icon(name:r.app,size:25)
                Text(r.app).font(.system(size:12.5,weight:.semibold)).lineLimit(1)
                Text(shortTime(job?.at ?? r.at,now:tray.now)).font(.system(size:11.5)).foregroundStyle(soft)
                Spacer()
                if asks.count>1 {
                    Button {questionIndex=(questionIndex+1)%asks.count;fullProposal=false;tray.confirm=nil} label:{
                        HStack(spacing:5){Text("\(questionIndex+1) / \(asks.count)").monospacedDigit();Image(systemName:"chevron.right")}
                    }.font(.system(size:12))
                }else {
                    Text(r.needsKind=="approval" ? "待审批":r.needsKind=="input" ? "待回答":"待决定")
                     .font(.system(size:11.5,weight:.medium)).foregroundStyle(amber)
                }
            }
            if tray.hidden {
                Button("显示问题与选项"){tray.privacy()}.padding(.vertical,5)
            }else{
                if !tray.focus, let item=d?.handoff(at:tray.now)?.rows.first(where:{$0.rev==r.rev && $0.kind=="decision"}) {
                    Text(item.reason+" · "+item.estimate).font(.system(size:11.5,weight:.medium)).foregroundStyle(mint).lineLimit(2)
                }
                if let end=r.expiresAt {Text(timeText(end)+" 前确认").font(.system(size:12)).foregroundStyle(amber)}
                Text(r.title).font(.system(size:15.5,weight:.semibold)).lineLimit(fullProposal ? nil:2)
                if let job,job.waiting {
                    let body=job.state=="review" ? job.answer ?? "":job.question ?? ""
                    if !body.isEmpty {
                        Text(body).font(.system(size:13.5)).lineSpacing(3).lineLimit(fullProposal ? nil:3).foregroundStyle(soft)
                    }
                    if (body.count>43 || body.contains("\n") || r.title.count>32) {
                        Button(fullProposal ? "收起":"展开全文"){withAnimation(animation){fullProposal.toggle()}}.foregroundStyle(blue).font(.system(size:12))
                    }
                }
                HStack(spacing:7){
                    if let job, tray.confirm==job.rev {
                        Text(job.state=="review" ? "取消后续派发？":"只中断当前这轮？").font(.system(size:13,weight:.medium))
                        Spacer()
                        Button("返回"){tray.confirm=nil}.foregroundStyle(soft).padding(.horizontal,8)
                        Button(job.state=="review" ? "确认取消":"确认中断"){tray.act(job,"stop")}.foregroundStyle(.white).font(.system(size:12,weight:.semibold)).padding(.horizontal,12).frame(height:31).background(Color(0xb64129),in:Capsule())
                    }else{
                    if let job,job.waiting {
                        Menu {
                            Button(job.state=="review" ? "取消后续派发…":"中断本轮…"){tray.confirm=job.rev}
                            Button("在工作台查看"){tray.open("tasks")}
                        } label:{Image(systemName:"ellipsis.circle").font(.system(size:15)).foregroundStyle(soft)}
                        .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("更多任务操作")
                    }
                    Spacer(minLength:2)
                    if (r.expiresAt ?? .infinity)>tray.now+1850 {
                        Button {tray.reminder(r,"later")} label:{Image(systemName:"clock");Text("稍后 30 分钟")}.font(.system(size:12)).foregroundStyle(soft)
                    }
                    if let job,job.waiting {
                        if job.state=="review" {
                            Button {tray.act(job,"continue")} label:{
                                HStack(spacing:6){Text(Work.dispatchTitle);Image(systemName:"arrow.right").font(.system(size:11,weight:.bold))}
                                .font(.system(size:13,weight:.semibold)).foregroundStyle(paper).padding(.horizontal,13).frame(height:32).fixedSize(horizontal:true,vertical:false).background(ink,in:Capsule())
                            }.help("立即派发下一轮文字任务，发出后不保证能撤回")
                        }
                    } else if r.meeting {
                        Button("查看会议 ↗"){tray.open(r.destination)}.foregroundStyle(blue)
                    } else if r.managed {
                        Button("查看任务 ↗"){tray.open("tasks")}.foregroundStyle(blue)
                    } else if let w=work,d?.launch.contains(w.app)==true {
                        Button((w.route ?? "打开应用")+" ↗"){tray.jump(w)}.foregroundStyle(blue)
                    }else{ Button("查看详情 ↗"){tray.open("attention")}.foregroundStyle(blue) }
                    }
                }.frame(minHeight:28)
                if let job,job.state=="waiting",tray.confirm != job.rev{choices(job)}
            }
        }.frame(maxWidth:.infinity,alignment:.leading).padding(.horizontal,15).padding(.vertical,13)
         .background(tile,in:RoundedRectangle(cornerRadius:17))
         .overlay(RoundedRectangle(cornerRadius:17).stroke(amber.opacity(0.17),lineWidth:0.8))
         .shadow(color:Color(0x86430b).opacity(0.057),radius:8,y:3)
         .disabled(tray.working)
    }
    private func choices(_ job:Work)->some View{
        VStack(spacing:6){
            ForEach(Array((job.choices ?? []).enumerated()),id:\.offset){i,choice in
                Button{tray.act(job,i)} label:{
                    HStack{Text(choice).multilineTextAlignment(.leading);Spacer();Image(systemName:"arrow.right")}
                        .font(.system(size:13,weight:.medium)).padding(9).background(ink.opacity(0.055),in:RoundedRectangle(cornerRadius:9))
                }
            }
        }
    }

    @ViewBuilder private func switcher(_ d:Board)->some View{
        if showScope {
            VStack(alignment:.leading,spacing:6) {
                ForEach(Array(Set(d.teams+d.limited)).sorted(),id:\.self){k in
                    HStack{Text(k);Spacer();Text(d.sources[k] ?? "独立任务").foregroundStyle(soft).lineLimit(2)}
                }
                Button("管理接入 ↗"){tray.open("manage")}.foregroundStyle(blue)
            }.font(.system(size:12)).padding(.horizontal,20).padding(.bottom,12)
        }
        HStack(spacing:2){
            ForEach([1,0,2,3],id:\.self){i in
                Button {
                    withAnimation(animation){
                        if i==3 {quotaListState.enter(d.balances(tray.now))}
                        tray.selectTab(i);member="";extra=false
                    }
                } label:{
                    HStack(spacing:5){
                        Text(["动态","成员","待查","额度"][i])
                        if i==2 && attentionCount>0 {Text(String(attentionCount)).font(.system(size:11.5,weight:.medium,design:.rounded)).monospacedDigit().opacity(0.8)}
                    }.foregroundStyle(tray.tab==i ? ink:soft)
                     .font(.system(size:13,weight:tray.tab==i ? .semibold:.medium))
                     .padding(.horizontal,11).frame(height:28)
                     .background {
                         if tray.tab==i {Capsule().fill(tile).shadow(color:.black.opacity(dark ? 0.25:0.09),radius:2,y:1).matchedGeometryEffect(id:"selector",in:tabs)}
                     }
                }.accessibilityAddTraits(tray.tab==i ? .isSelected:[])
            }
        }.padding(3).background(ink.opacity(0.052),in:Capsule())
        .frame(maxWidth:.infinity,alignment:.leading).padding(.horizontal,16)
        .overlay(alignment:.trailing){
            Button{withAnimation(animation){tray.privacy()}}label:{
                Image(systemName:tray.hidden ? "eye.slash":"eye").font(.system(size:14)).foregroundStyle(soft).frame(width:32,height:29)
            }.modifier(Hover()).accessibilityLabel(tray.hidden ? "显示任务标题":"隐藏任务标题").help(tray.hidden ? "显示标题和操作":"隐藏标题和操作").padding(.trailing,15)
        }
    }

    @ViewBuilder private func timeline(_ d:Board)->some View {
        let rows=visibleRows(d.activities(tray.now))
        let count=asks.isEmpty ? 5 : 3
        if rows.isEmpty {
            VStack(spacing:6){
                Image(systemName:"leaf").font(.system(size:20)).foregroundStyle(mint)
                Text(asks.isEmpty ? "暂无进行中的任务或新回复":"暂无其他动态").foregroundStyle(soft)
            }.padding(.vertical,19).frame(maxWidth:.infinity)
        }else{
            ForEach(Array(rows.prefix(extra ? rows.count:count)),id:\.identity){w in line(w)}
            if rows.count>count {Button(extra ? "收起":"查看其余 \(rows.count-count) 条"){withAnimation(animation){extra.toggle()}}.font(.system(size:12)).foregroundStyle(soft).padding(6)}
        }
    }
    @ViewBuilder private func teams(_ d:Board)->some View {
        ForEach(names(d),id:\.self){name in
            let rows=visibleRows(d.memberRows(name))
            let busy=rows.filter(\.active).count, fresh=rows.filter(\.unread).count, pending=rows.filter(\.waiting).count
            let idle = !rows.isEmpty && rows.allSatisfy{$0.state=="idle"}
            let onlyUnknown = !rows.isEmpty && rows.allSatisfy{$0.state=="unknown"}
            let hint = pending>0 ? "\(pending) 待决定" : busy>0 ? "\(busy) 进行中" :
                fresh>0 ? "\(fresh) 新动态" : idle ? "空闲" : onlyUnknown ? "状态未知" :
                rows.isEmpty ? "暂无记录" : "\(rows.count) 条记录"
            let top = rows.first
            let source = d.sources[name] ?? "余量独立任务"
            let count = "\(rows.count) 条记录"
            let latest = idle ? rows.map(\.date).max() ?? 0 : 0
            let caption = member==name ? source + " · " + count :
                latest>0 && latest<=tray.now ? "最近活动 · " + shortTime(latest,now:tray.now) :
                tray.hidden || idle || onlyUnknown ? source : (top?.title ?? source)
            Button{withAnimation(animation){
                member=member==name ? "":name;allRows=false;tray.expanded=nil;tray.confirm=nil
            }}label:{
                HStack(spacing:10){
                    Icon(name:name).overlay(alignment:.topTrailing){
                        if fresh>0 && !tray.focus {
                            Circle().fill(blue).frame(width:7,height:7).overlay(Circle().stroke(paper,lineWidth:1.6))
                        }
                    }
                    VStack(alignment:.leading,spacing:2){
                        Text(name).font(.system(size:14,weight:.semibold))
                        Text(caption).lineLimit(1).foregroundStyle(soft).font(.system(size:12))
                    }
                    Spacer(minLength:1)
                    HStack(spacing:5){
                        if busy>0 && pending==0 && !tray.focus {Beat(color:mint)}
                        Text(hint).font(.system(size:12,weight:.medium))
                    }.foregroundStyle(pending>0 ? amber:busy>0 ? mint:soft).fixedSize()
                    caret(member==name)
                }.padding(.vertical,8).padding(.horizontal,8)
            }.modifier(Hover())
            if member==name {
                VStack(spacing:0) {
                    ForEach(Array(rows.prefix(allRows ? rows.count:3)),id:\.identity){w in line(w,compact:true)}
                    if rows.count>3 {
                        Button(allRows ? "收起":"查看其余 \(rows.count-3) 条"){
                            withAnimation(animation){allRows.toggle();tray.expanded=nil;tray.confirm=nil}
                        }.font(.system(size:12)).foregroundStyle(soft).padding(.vertical,6)
                    }
                }.padding(4).background(ink.opacity(0.035),in:RoundedRectangle(cornerRadius:14))
            }
        }
        if names(d).isEmpty {
            if tray.focus || card != nil {Text("暂无其他进行中的任务").foregroundStyle(soft).padding(.vertical,16)}
            else {Button("管理接入 ↗"){tray.open("manage")}.padding()}
        }
    }
    @ViewBuilder private func archive(_ d:Board)->some View {
        if !silenced.isEmpty {
            section("已收起提醒")
            ForEach(silenced,id:\.rev){r in
                HStack{
                    Button(tray.hidden ? r.app:r.title){tray.open("handoff")}.lineLimit(1)
                    Spacer()
                    if !tray.hidden {Button("恢复"){tray.reminder(r,"undo")}.foregroundStyle(blue).disabled(!tray.showActions)}
                }.padding(9)
            }
        }
        if !later.isEmpty {section("稍后提醒")}
        ForEach(later,id:\.rev){r in
            HStack{
                Icon(name:r.app,size:30)
                VStack(alignment:.leading,spacing:2){Text(tray.hidden ? r.app:r.title).lineLimit(1);Text(timeText(r.until)+" 再提醒").font(.system(size:11)).foregroundStyle(soft)}
                Spacer()
                if !tray.hidden {Button("移回"){tray.reminder(r,"undo")}.foregroundStyle(blue).disabled(!tray.showActions)}
            }.padding(9)
        }
        if !issues.isEmpty {section("中断或失败")}
        ForEach(issues,id:\.rev){r in
            if let w=d.all.first(where:{r.matches($0)}){line(w,reminder:r)}
            else{Button(tray.hidden ? r.app:r.title){tray.open(r.destination)}.padding(8)}
        }
        if !candidates.isEmpty {section("状态待核实")}
        ForEach(candidates,id:\.identity){w in line(w)}
        if attentionCount==0{Text("暂未发现需要排查的记录").foregroundStyle(soft).padding(.vertical,20)}
    }
    private func section(_ t:String)->some View {
        Text(t).font(.system(size:11.5,weight:.medium)).foregroundStyle(soft).frame(maxWidth:.infinity,alignment:.leading).padding(.leading,9).padding(.top,7)
    }
    private func caret(_ on:Bool)->some View{
        Image(systemName:"chevron.right").font(.system(size:10,weight:.semibold)).foregroundStyle(soft.opacity(0.7)).rotationEffect(.degrees(on ? 90:0))
    }
    private func line(_ w:Work,compact:Bool=false,reminder:Reminder?=nil)->some View {
        let open=tray.expanded==w.identity
        let color=w.waiting || w.issue ? amber : w.active ? mint : w.unread ? blue : soft
        let name=tray.hidden ? w.app : w.title
        let sub=(compact || tray.hidden ? "":w.app+"  ·  ")+shortTime(w.date,now:tray.now)
        return VStack(alignment:.leading,spacing:0){
            Button {
                withAnimation(animation){tray.expanded=open ? nil:w.identity;tray.confirm=nil;details=false}
            } label: {
                HStack(spacing:10){
                    if !compact {Icon(name:w.app)}
                    VStack(alignment:.leading,spacing:3){
                        Text(name).font(.system(size:14,weight:.medium)).lineLimit(open ? 3:1).multilineTextAlignment(.leading).truncationMode(.tail)
                        Text(sub).font(.system(size:11.8)).foregroundStyle(soft).lineLimit(1)
                    }
                    Spacer(minLength:1)
                    HStack(spacing:5){
                        if w.active && !tray.focus {Beat(color:color)}
                        else if w.unread {Circle().fill(color).frame(width:6,height:6)}
                        else if w.complete {Image(systemName:"checkmark").font(.system(size:10,weight:.bold))}
                        Text(w.label).font(.system(size:12,weight:.medium))
                    }.foregroundStyle(color).fixedSize()
                    caret(open)
                }.padding(.horizontal,8).padding(.vertical,7)
            }.modifier(Hover())
            if open {rowBody(w,reminder:reminder)}
        }.background(open ? tile:Color.clear,in:RoundedRectangle(cornerRadius:14))
         .padding(.vertical,1)
    }
    @ViewBuilder private func rowBody(_ w:Work,reminder:Reminder?)->some View{
        let task=tray.job(w)
        VStack(alignment:.leading,spacing:9) {
            if tray.hidden {
                Button("显示标题和操作"){tray.privacy()}.foregroundStyle(blue)
            }else if let j=task {
                if let msg=j.question,!msg.isEmpty {Text(msg).font(.system(size:12.5)).foregroundStyle(soft)}
                if let text=j.answer,!text.isEmpty {
                    Text(text).font(.system(size:13)).lineLimit(details ? nil:3).textSelection(.enabled)
                    if text.count>60 || text.contains("\n") {Button(details ? "收起全文":"展开全文"){details.toggle()}.foregroundStyle(blue)}
                }
                if j.state=="waiting",tray.confirm != j.rev{choices(j)}
                if tray.confirm==j.rev {
                    HStack{
                        Text(j.state=="review" ? "取消后续派发？":"中断当前这轮？").font(.system(size:13,weight:.medium))
                        Spacer()
                        Button("返回"){tray.confirm=nil}.foregroundStyle(soft)
                        Button("确认"){tray.act(j,"stop")}.foregroundStyle(.red).padding(.horizontal,7).padding(.vertical,4)
                    }
                } else {
                    HStack{
                        if j.state=="review"{
                            Button(Work.dispatchTitle){tray.act(j,"continue")}.foregroundStyle(mint)
                                .help("立即派发下一轮文字任务，发出后不保证能撤回")
                        }
                        if ["review","running","waiting"].contains(j.state){
                            Button(j.state=="review" ? "取消后续":"中断本轮"){tray.confirm=j.rev}.foregroundStyle(amber).padding(.vertical,4)
                        }
                        Spacer()
                        Button("任务详情 ↗"){tray.open("tasks")}.foregroundStyle(blue)
                    }
                }
            }else if w.managed {Button("在后台任务中查看 ↗"){tray.open("tasks")}.foregroundStyle(blue)}
            else {
                if let source=d?.sources[w.app]{Text(source).foregroundStyle(soft).font(.system(size:11.5))}
                if d?.launch.contains(w.app)==true {
                    Button{tray.jump(w)}label:{
                        Text((w.route ?? "打开 "+w.app)+" ↗").foregroundStyle(blue)
                    }.help("切换到原应用可能将消息标为已读")
                }
            }
            if let r=reminder,!tray.hidden {
                HStack{
                    if (r.expiresAt ?? .infinity)>tray.now+1850 {Button("稍后 30 分钟"){tray.reminder(r,"later")}}
                    Spacer()
                    Button("已看过"){tray.reminder(r,"ack")}
                }.foregroundStyle(soft)
            }
        }.font(.system(size:12.5,weight:.medium)).padding(.horizontal,13).padding(.bottom,13)
          .frame(maxWidth:.infinity,alignment:.leading).disabled(!tray.showActions)
    }
    private func valueColor(_ b:QuotaBucket)->Color {
        if b.historical(tray.now) {return soft}
        return b.unit=="%" && b.value<20 ? (dark ? Color(0xff9580) : Color(0xaf3927)):ink
    }
    private func track(_ b:QuotaBucket)->some View {
        GeometryReader {g in
            ZStack(alignment:.leading){
                Capsule().fill(ink.opacity(0.09))
                Capsule().fill(b.value<20 ? valueColor(b):mint).frame(width:max(0,g.size.width*b.value/100))
            }
        }.frame(height:4.5)
    }
    private func enterQuota(_ app:String){
        withAnimation(animation){
            quotaListState.enter(d?.balances(tray.now) ?? [],showing:app)
            tray.selectTab(3);member="";extra=false
        }
    }
    private func strip(_ d:Board)->some View {
        VStack(spacing:0){
            Divider().padding(.horizontal,9)
            Button{enterQuota("")}label:{
                HStack(spacing:5){
                    Text("剩余额度").fontWeight(.semibold)
                    Spacer()
                    Text("全部 \(d.balances(tray.now).count) 家")
                    Image(systemName:"chevron.right").font(.system(size:9,weight:.medium))
                }.padding(.horizontal,10).frame(height:27)
            }.font(.system(size:11.5)).foregroundStyle(soft)
            ForEach(d.highlights(tray.now)){p in
                Button{enterQuota(p.app)}label:{
                    HStack(spacing:6){
                        Icon(name:p.app,size:22)
                        Text(p.app).fontWeight(.medium).frame(width:82,alignment:.leading)
                        if let b=p.tightest(tray.now){
                            let old=b.historical(tray.now)
                            Text(old ? shortTime(b.at,now:tray.now):b.short)
                                .foregroundStyle(soft).font(.system(size:11)).lineLimit(1).minimumScaleFactor(0.85)
                                .frame(width:65,alignment:.leading)
                            if b.unit=="%" && !old { track(b) } else {Spacer(minLength:2)}
                            Text(old ? "上次 "+b.amount:b.amount).font(.system(size:12.5,weight:old ? .regular:.semibold,design:.rounded)).monospacedDigit().foregroundStyle(valueColor(b)).fixedSize()
                                .frame(minWidth:47,alignment:.trailing)
                        }else{
                            Spacer()
                            Text("暂无读数").font(.system(size:11)).foregroundStyle(soft)
                        }
                    }.padding(.horizontal,9).frame(height:27)
                }.font(.system(size:12)).modifier(Hover()).help("查看 "+p.app+" 各项额度和更新时间")
            }
        }.padding(.horizontal,11).padding(.bottom,8)
    }
    private func quotaCaption(_ p:Provider, _ first:QuotaBucket?, open:Bool)->String {
        if open {return p.source}
        guard let b=first else{return p.items.isEmpty ? p.note:"读数已到期"}
        if b.historical(tray.now) {
            return b.label + " · " + shortTime(b.at,now:tray.now) + "采集"
        }
        return b.label
    }
    @ViewBuilder private func quotaList(_ d:Board)->some View {
        let rows=quotaListState.rows(d.balances(tray.now))
        if rows.isEmpty{ Text("没有已启用的额度来源").foregroundStyle(soft).padding() }
        ForEach(rows) { p in
            let open=quotaListState.expanded.contains(p.app)
            let values=p.buckets(tray.now)
            let first=p.tightest(tray.now)
            VStack(spacing:0){
                Button {withAnimation(animation){quotaListState.toggle(p.app)}} label:{
                    HStack(spacing:8){
                        Icon(name:p.app,size:32)
                        VStack(alignment:.leading,spacing:2){
                            Text(p.app).font(.system(size:13.5,weight:.semibold))
                            Text(quotaCaption(p,first,open:open)).font(.system(size:11.5)).foregroundStyle(soft).lineLimit(1)
                        }
                        Spacer(minLength:2)
                        if !open, let b=first {
                            if b.historical(tray.now) {
                                Text("上次 "+b.amount).font(.system(size:12,weight:.regular)).foregroundStyle(soft)
                                    .monospacedDigit().fixedSize().help(timeText(b.at,day:true)+" 采集，仅供回看")
                            } else {
                                Text(b.amount).font(.system(size:13,weight:.medium)).foregroundStyle(valueColor(b)).monospacedDigit()
                            }
                        } else if values.isEmpty {Text("—").foregroundStyle(soft)}
                        caret(open)
                    }.padding(.horizontal,8).frame(height:48)
                }.modifier(Hover()).accessibilityValue(open ? "已展开":"已收起")
                if open {
                    VStack(alignment:.leading,spacing:5){
                        ForEach(values.indices,id:\.self){idx in
                            let b=values[idx]
                            let old=b.historical(tray.now)
                            HStack(spacing:6){
                                Text(b.label).font(.system(size:12.5,weight:.medium))
                                Spacer()
                                if old { Text("上次记录").font(.system(size:11)).foregroundStyle(soft) }
                                Text(b.amount).foregroundStyle(valueColor(b)).monospacedDigit().fontWeight(old ? .regular:.semibold)
                            }
                            if b.unit=="%" && !old {track(b)}
                            HStack{
                                Text(timeText(b.at,day:old)+" 采集")
                                Spacer()
                                if let end=b.resetsAt { Text(timeText(end,day:true)+" 重置") }
                                else if let end=b.expiresAt { Text(timeText(end,day:true)+" 到期") }
                            }.font(.system(size:11)).foregroundStyle(soft)
                            if idx+1<values.count {Divider()}
                        }
                        Text(values.isEmpty && !p.items.isEmpty ? "已过重置或到期时间，等待新读数":p.note)
                            .foregroundStyle(soft).font(.system(size:11.5)).fixedSize(horizontal:false,vertical:true)
                        if p.app=="Gemini" {
                            Button("打开 Gemini 用量限额 ↗"){
                                tray.post("limits",["app":"Gemini"],success:"已读取 Gemini 限额")
                            }.foregroundStyle(blue).disabled(!tray.showActions).help("将切换至 Gemini 设置里的用量限额")
                        }
                    }.padding(.horizontal,14).padding(.bottom,9)
                }
            }.background(open ? tile:Color.clear,in:RoundedRectangle(cornerRadius:14)).padding(.vertical,1)
        }
    }
    private var appearanceControl: some View {
        HStack(spacing: 0) {
            ForEach(TrayAppearance.allCases, id: \.self) { mode in
                let chosen = tray.trayAppearance == mode
                Button {
                    tray.chooseAppearance(mode)
                } label: {
                    Image(systemName: mode.icon)
                        .font(.system(size: 13, weight: .medium))
                        .foregroundStyle(chosen ? (dark ? Color(0x1c3331) : .white) : soft)
                        .frame(width: 29, height: 26)
                        .background {
                            if chosen {
                                Capsule().fill(dark ? Color(0xaff0d6) : Color(0x3269c4))
                                    .shadow(color: .black.opacity(dark ? 0.22 : 0.10), radius: 2, y: 1)
                            }
                        }
                }
                .modifier(Hover())
                .accessibilityLabel("外观 · " + mode.label)
                .accessibilityAddTraits(chosen ? .isSelected : [])
                .help("菜单外观 · " + mode.label + (chosen ? "（当前）" : ""))
            }
        }.padding(3).background(ink.opacity(0.07), in: Capsule())
    }
    private var footer:some View{
        HStack(spacing:5){
            Button{tray.post("attention",["cmd":tray.focus ? "return":"focus"],success:tray.focus ? "已结束专注":"已开启 45 分钟专注")}label:{
                HStack(spacing:6){Image(systemName:tray.focus ? "timer":"scope");Text(tray.focus ? "结束专注":"专注 45 分钟")}
                    .font(.system(size:13,weight:.medium)).foregroundStyle(tray.focus ? soft:ink)
                    .padding(.horizontal,5).frame(height:32)
            }.modifier(Hover()).disabled(!tray.showActions)
            Spacer(minLength:0)
            appearanceControl
            Spacer(minLength:0)
            Menu {
                Button("收工检查"){tray.open("handoff")}
                if d?.only == nil || ["Codex","Antigravity"].contains(d?.only ?? "") {
                    Button("后台文字任务"){tray.open("tasks")}
                }
                if d?.only == nil {Button("项目会议室"){tray.open("room")}}
                Button("待办和变动"){tray.open("attention")}
                Button("用量明细"){tray.open("usage")}
                Divider()
                Button("接入管理"){tray.open("manage")}
                Button("刷新状态"){tray.refresh=true;tray.retry(manual:true)}
                Divider()
                Picker("菜单外观", selection: Binding(get: { tray.trayAppearance }, set: tray.chooseAppearance)) {
                    ForEach(TrayAppearance.allCases, id: \.self) { mode in
                        Label(mode.label, systemImage: mode.icon).tag(mode)
                    }
                }.pickerStyle(.menu)
                Divider()
                login.actions(tray)
                Divider()
                Button("退出余量菜单栏"){NSApp.terminate(nil)}
            }label:{Image(systemName:"ellipsis.circle").font(.system(size:16)).foregroundStyle(soft).frame(width:25,height:30)}
              .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("更多")
            Button{tray.open("")}label:{
                HStack(spacing:6){Text("工作台");Image(systemName:"arrow.up.right").font(.system(size:11,weight:.semibold))}
                    .font(.system(size:13,weight:.medium)).padding(.horizontal,14).frame(height:33)
                    .background(tile,in:Capsule()).overlay(Capsule().stroke(ink.opacity(0.1),lineWidth:0.8))
            }
        }.padding(.horizontal,15).overlay(alignment:.top){Divider().padding(.horizontal,19).offset(y:-11)}
    }
}
