#!/usr/bin/env python3
"""Patch upstream yetone/alma ios-native for Xcode 26.3 / Swift 6.2 & SideStore."""
from __future__ import annotations

import re
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    assert count == 1, f"[{label}] Expected 1 match in {path}, found {count}:\n{old}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"OK: {label} ({path.name})")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} <alma-src-dir>")
    src = Path(sys.argv[1])
    ios = src / "ios-native"
    alma = ios / "Alma"

    # 1. project.yml: strip App Store iOS 27 SDK gate, extensions & DEVELOPMENT_TEAM
    yml_path = ios / "project.yml"
    txt = yml_path.read_text(encoding="utf-8")
    new_txt, n1 = re.subn(r"    preBuildScripts:\n.*?(?=    info:)", "", txt, flags=re.S)
    assert n1 == 1, f"Expected 1 preBuildScripts block, matched {n1}"
    new_txt, n2 = re.subn(r"      - target: AlmaWidgets\n", "", new_txt)
    new_txt, n3 = re.subn(r"      - target: AlmaShare\n", "", new_txt)
    assert n2 == 1 and n3 == 1, f"Extension dep removal mismatch: {n2}, {n3}"
    new_txt = new_txt.replace("DEVELOPMENT_TEAM: LY7MVTUDZG", 'DEVELOPMENT_TEAM: ""')
    yml_path.write_text(new_txt, encoding="utf-8")
    print("OK: project.yml")

    # 2. Empty entitlements for single-AppID SideStore self-signing
    ent_path = alma / "Alma.entitlements"
    ent_path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n'
        '<dict/>\n'
        '</plist>\n',
        encoding="utf-8",
    )
    print("OK: Alma.entitlements")

    # 3. Disambiguate CGFloat vs Double inside .opacity(...) for Swift 6.2
    replace_once(
        alma / "Design/BandCollapse.swift",
        ".opacity(1 - c / collapse.room)",
        ".opacity(Double(1 - c / collapse.room))",
        "BandCollapse opacity",
    )
    replace_once(
        alma / "Threads/ThreadsView.swift",
        ".opacity(1 - p * 0.12)",
        ".opacity(Double(1 - p * 0.12))",
        "ThreadsView opacity",
    )

    # 4. BotAvatarLive.swift: explicit CGFloat locals for Bezier math
    replace_once(
        alma / "Personal/BotAvatarLive.swift",
        """            case .quadCurve(let to, let c):
                for i in 1...24 {
                    let t = CGFloat(i) / 24, u = 1 - t
                    pts.append(CGPoint(x: u * u * cur.x + 2 * u * t * c.x + t * t * to.x,
                                       y: u * u * cur.y + 2 * u * t * c.y + t * t * to.y))
                }
                cur = to
            case .curve(let to, let c1, let c2):
                for i in 1...24 {
                    let t = CGFloat(i) / 24, u = 1 - t
                    let a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t
                    pts.append(CGPoint(x: a * cur.x + b * c1.x + c * c2.x + d * to.x,
                                       y: a * cur.y + b * c1.y + c * c2.y + d * to.y))
                }""",
        """            case .quadCurve(let to, let c):
                for i in 1...24 {
                    let t: CGFloat = CGFloat(i) / 24
                    let u: CGFloat = 1 - t
                    let uu: CGFloat = u * u
                    let ut2: CGFloat = 2 * u * t
                    let tt: CGFloat = t * t
                    let px: CGFloat = uu * cur.x + ut2 * c.x + tt * to.x
                    let py: CGFloat = uu * cur.y + ut2 * c.y + tt * to.y
                    pts.append(CGPoint(x: px, y: py))
                }
                cur = to
            case .curve(let to, let c1, let c2):
                for i in 1...24 {
                    let t: CGFloat = CGFloat(i) / 24
                    let u: CGFloat = 1 - t
                    let a: CGFloat = u * u * u
                    let b: CGFloat = 3 * u * u * t
                    let c: CGFloat = 3 * u * t * t
                    let d: CGFloat = t * t * t
                    let px: CGFloat = a * cur.x + b * c1.x + c * c2.x + d * to.x
                    let py: CGFloat = a * cur.y + b * c1.y + c * c2.y + d * to.y
                    pts.append(CGPoint(x: px, y: py))
                }""",
        "BotAvatarLive.flatten",
    )

    # 5. AgentsHomeView.swift: pageHeader (NOT @ViewBuilder -> use return)
    replace_once(
        alma / "Agents/AgentsHomeView.swift",
        """    private func pageHeader(_ snapshot: HerdrSnapshot, _ agents: AgentFleet?) -> some View {
        HStack(spacing: 8) {
            if !inTabs {
                PageHeaderBack()
            } else if let onBack {
                Button {
                    Haptics.selection()
                    onBack()
                } label: {
                    Image(systemName: "chevron.left").pageHeaderCircle()
                }
                .buttonStyle(.pressable)
                .accessibilityLabel("Back")
            }
            // Back, the gaps and More and New Tab's capsule on the right.
            RouteTitleMenu(title: asSide ? deviceTitle : title(snapshot), menuShown: asSide || menuShown(snapshot), mark: asSide ? nil : "HerdrMark",
                           subtitle: linkNote(agents, snapshot),
                           maxWidth: headerWidth > 0 ? max(100, headerWidth - (inTabs && onBack == nil ? 0 : 44 + 4) - 8 - 8 - (asSide && !inTabs ? 0 : (inTabs ? 3 : 2) * 44 + 4)) : nil) {""",
        """    private func pageHeader(_ snapshot: HerdrSnapshot, _ agents: AgentFleet?) -> some View {
        let backW: CGFloat = (inTabs && onBack == nil) ? 0 : (44 + 4)
        let rightBtns: CGFloat = inTabs ? 3 : 2
        let rightW: CGFloat = (asSide && !inTabs) ? 0 : (rightBtns * 44 + 4)
        let titleMaxWidth: CGFloat? = headerWidth > 0 ? max(100, headerWidth - backW - 8 - 8 - rightW) : nil
        return HStack(spacing: 8) {
            if !inTabs {
                PageHeaderBack()
            } else if let onBack {
                Button {
                    Haptics.selection()
                    onBack()
                } label: {
                    Image(systemName: "chevron.left").pageHeaderCircle()
                }
                .buttonStyle(.pressable)
                .accessibilityLabel("Back")
            }
            // Back, the gaps and More and New Tab's capsule on the right.
            RouteTitleMenu(title: asSide ? deviceTitle : title(snapshot), menuShown: asSide || menuShown(snapshot), mark: asSide ? nil : "HerdrMark",
                           subtitle: linkNote(agents, snapshot),
                           maxWidth: titleMaxWidth) {""",
        "AgentsHomeView.pageHeader",
    )

    # 6. AgentScreen.swift: body (implicit @ViewBuilder -> NO return)
    agent_screen = alma / "Agents/AgentScreen.swift"
    replace_once(
        agent_screen,
        """        GeometryReader { geo in
            screen.onChange(of: geo.size, initial: true) { _, size in viewport = size }
        }""",
        """        let _s1 = GeometryReader { geo in
            screen.onChange(of: geo.size, initial: true) { _, size in viewport = size }
        }""",
        "AgentScreen _s1",
    )
    replace_once(
        agent_screen,
        """        // back floats over the corner.
        .safeAreaInset(edge: .bottom, spacing: 0) {""",
        """        // back floats over the corner.
        let _s2 = _s1
        .safeAreaInset(edge: .bottom, spacing: 0) {""",
        "AgentScreen _s2",
    )
    replace_once(
        agent_screen,
        """        .background(RailMidProbe(mid: $railMid, keyboardUp: keyboardUp))""",
        """        let _s3 = _s2
        .background(RailMidProbe(mid: $railMid, keyboardUp: keyboardUp))""",
        "AgentScreen _s3",
    )
    replace_once(
        agent_screen,
        """        .task(id: pane.id) { await feed.run(agents, paneID: pane.id) }""",
        """        _s3
        .task(id: pane.id) { await feed.run(agents, paneID: pane.id) }""",
        "AgentScreen final _s3",
    )

    # 7. AgentsHomeView.swift: fullPage (@ViewBuilder -> NO return)
    agents_home = alma / "Agents/AgentsHomeView.swift"
    replace_once(
        agents_home,
        """        scrollingList(agents: agents, snapshot: snapshot, urgent: urgent, later: later, hits: hits)""",
        """        let _s1 = scrollingList(agents: agents, snapshot: snapshot, urgent: urgent, later: later, hits: hits)""",
        "AgentsHomeView _s1",
    )
    replace_once(
        agents_home,
        """        .modifier(AgentsStandaloneChrome(""",
        """        let _s2 = _s1
        .modifier(AgentsStandaloneChrome(""",
        "AgentsHomeView _s2",
    )
    replace_once(
        agents_home,
        """            sideSwitch: { sideSwitch(agents) }
        ))
        .toolbar {
            if !embeddedInPhoneHost || showToolbar {
                if editMode.isEditing {
                    ToolbarItem(placement: embeddedInPhoneHost && headerInPage ? .bottomBar : .confirmationAction) {
                        Button("Done") { withAnimation(Motion.snappy) { editMode = .inactive } }
                    }
                } else if asSide, !inTabs {
                    // Where the chats' list has its Settings and new chat.
                    ToolbarItem(placement: .bottomBar) {
                        HStack(spacing: 4) {
                            if let sideSettings { SidebarSettingsButton(settings: sideSettings.run) }
                            Menu { MenuRows(items: moreItems(snapshot, agents)) } label: {
                                Image(systemName: "ellipsis")
                                    .frame(width: 36, height: 36)
                                    .contentShape(Rectangle())
                            }
                            .accessibilityLabel("More")
                            .accessibilityIdentifier("herdrMore")
                        }
                        .font(.system(size: 17, weight: .medium))
                    }
                    if #available(iOS 26.0, *) {
                        ToolbarSpacer(.flexible, placement: .bottomBar)
                    } else {
                        ToolbarItem(placement: .bottomBar) { Spacer() }
                    }
                    ToolbarItem(placement: .bottomBar) {
                        newTabButton(snapshot, glyph: "square.and.pencil", system: true)
                            .task { await fleet?.loadAgents() }
                    }
                } else if !raised {
                    if inTabs, let sideSettings {
                        ToolbarItem(placement: .topBarLeading) {
                            Button { sideSettings() } label: { SettingsBarLabel() }
                                .accessibilityLabel("Settings")
                                .accessibilityIdentifier("threadsSettings")
                        }
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        // The indexes and the rarer action live here, out of the
                        // way of the conversations.
                        moreButton(snapshot, agents)
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        newTabButton(snapshot)
                            .task { await fleet?.loadAgents() }
                    }
                }
            }
        }""",
        """            sideSwitch: { sideSwitch(agents) }
        ))
        let _tbShow = !embeddedInPhoneHost || showToolbar
        let _tbEdit = _tbShow && editMode.isEditing
        let _tbSide = _tbShow && !editMode.isEditing && asSide && !inTabs
        let _tbDefault = _tbShow && !editMode.isEditing && !(asSide && !inTabs) && !raised
        let _s3a = _s2
        .toolbar {
            if _tbEdit {
                ToolbarItem(placement: embeddedInPhoneHost && headerInPage ? .bottomBar : .confirmationAction) {
                    Button("Done") { withAnimation(Motion.snappy) { editMode = .inactive } }
                }
            }
        }
        let _s3b = _s3a
        .toolbar {
            if _tbSide {
                // Where the chats' list has its Settings and new chat.
                ToolbarItem(placement: .bottomBar) {
                    HStack(spacing: 4) {
                        if let sideSettings { SidebarSettingsButton(settings: sideSettings.run) }
                        Menu { MenuRows(items: moreItems(snapshot, agents)) } label: {
                            Image(systemName: "ellipsis")
                                .frame(width: 36, height: 36)
                                .contentShape(Rectangle())
                        }
                        .accessibilityLabel("More")
                        .accessibilityIdentifier("herdrMore")
                    }
                    .font(.system(size: 17, weight: .medium))
                }
                if #available(iOS 26.0, *) {
                    ToolbarSpacer(.flexible, placement: .bottomBar)
                } else {
                    ToolbarItem(placement: .bottomBar) { Spacer() }
                }
                ToolbarItem(placement: .bottomBar) {
                    newTabButton(snapshot, glyph: "square.and.pencil", system: true)
                        .task { await fleet?.loadAgents() }
                }
            }
        }
        let _s3 = _s3b
        .toolbar {
            if _tbDefault {
                if inTabs, let sideSettings {
                    ToolbarItem(placement: .topBarLeading) {
                        Button { sideSettings() } label: { SettingsBarLabel() }
                            .accessibilityLabel("Settings")
                            .accessibilityIdentifier("threadsSettings")
                    }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    // The indexes and the rarer action live here, out of the
                    // way of the conversations.
                    moreButton(snapshot, agents)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    newTabButton(snapshot)
                        .task { await fleet?.loadAgents() }
                }
            }
        }""",
        "AgentsHomeView split _s3 toolbars",
    )
    replace_once(
        agents_home,
        """        .simulatorLauncher(pickerShown: $simulatorsShown, device: $simulator)""",
        """        let _s4 = _s3
        .simulatorLauncher(pickerShown: $simulatorsShown, device: $simulator)""",
        "AgentsHomeView _s4",
    )
    replace_once(
        agents_home,
        """        #endif
        .apartSheet(isPresented: $creatingWorkspace, size: .half) {""",
        """        #endif
        let _s5 = _s4
        .apartSheet(isPresented: $creatingWorkspace, size: .half) {""",
        "AgentsHomeView _s5",
    )
    replace_once(
        agents_home,
        """        .overlay {
            if let hits, hits.isEmpty, !snapshot.workspaces.isEmpty {""",
        """        let _s6 = _s5
        .overlay {
            if let hits, hits.isEmpty, !snapshot.workspaces.isEmpty {""",
        "AgentsHomeView _s6",
    )
    replace_once(
        agents_home,
        """        .modifier(TabDialogs(""",
        """        let _s7 = _s6
        .modifier(TabDialogs(""",
        "AgentsHomeView _s7",
    )
    replace_once(
        agents_home,
        """        .confirmationDialog("Later", isPresented: Binding { snoozing != nil } set: { if !$0 { snoozing = nil } }, presenting: snoozing) { tab in""",
        """        _s7
        .confirmationDialog("Later", isPresented: Binding { snoozing != nil } set: { if !$0 { snoozing = nil } }, presenting: snoozing) { tab in""",
        "AgentsHomeView final _s7",
    )

    # 8. BoardsView.swift: body (implicit @ViewBuilder -> NO return)
    boards = alma / "Boards/BoardsView.swift"
    replace_once(
        boards,
        """        let board = store.board
        Group {
            if wide {""",
        """        let board = store.board
        let _s1 = Group {
            if wide {""",
        "BoardsView _s1",
    )
    replace_once(
        boards,
        """        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Menu("More", systemImage: "ellipsis") {""",
        """        .navigationBarTitleDisplayMode(.inline)
        let _s2 = _s1
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Menu("More", systemImage: "ellipsis") {""",
        "BoardsView _s2",
    )
    replace_once(
        boards,
        """        .apartSheet(isPresented: $adding, size: .half) {""",
        """        let _s3 = _s2
        .apartSheet(isPresented: $adding, size: .half) {""",
        "BoardsView _s3",
    )
    replace_once(
        boards,
        """        .confirmationDialog("Move to",""",
        """        _s3
        .confirmationDialog("Move to",""",
        "BoardsView final _s3",
    )

    # 9. ScreenFullView.swift: body (implicit @ViewBuilder -> NO return)
    screen_full = alma / "Artifacts/ScreenFullView.swift"
    replace_once(
        screen_full,
        """    var body: some View {
        ZStack {""",
        """    var body: some View {
        let _s1 = ZStack {""",
        "ScreenFullView _s1",
    )
    replace_once(
        screen_full,
        """        .overlay(alignment: .top) {
            VStack(spacing: 0) {""",
        """        let _s2 = _s1
        .overlay(alignment: .top) {
            VStack(spacing: 0) {""",
        "ScreenFullView _s2",
    )
    replace_once(
        screen_full,
        """        .overlay {
            // The phone's keyboard up, the row over it has the same""",
        """        let _s3 = _s2
        .overlay {
            // The phone's keyboard up, the row over it has the same""",
        "ScreenFullView _s3",
    )
    replace_once(
        screen_full,
        """        .onChange(of: game == .controller && live.bound, initial: true)""",
        """        let _s4 = _s3
        .onChange(of: game == .controller && live.bound, initial: true)""",
        "ScreenFullView _s4",
    )
    replace_once(
        screen_full,
        """        .overlay(alignment: .bottom) {
            VStack(spacing: 0) {""",
        """        let _s5 = _s4
        .overlay(alignment: .bottom) {
            VStack(spacing: 0) {""",
        "ScreenFullView _s5",
    )
    replace_once(
        screen_full,
        """        .statusBarHidden(landscape || flat)""",
        """        _s5
        .statusBarHidden(landscape || flat)""",
        "ScreenFullView final _s5",
    )

    # 10. ScreenLiveView.swift: body & GeometryReader (both @ViewBuilder -> NO return)
    screen_live = alma / "Artifacts/ScreenLiveView.swift"
    replace_once(
        screen_live,
        """            GeometryReader { room in""",
        """            let _geo = GeometryReader { room in""",
        "ScreenLiveView _geo",
    )
    replace_once(
        screen_live,
        """            }
            .transaction { if $0.animation != Self.morph { $0.animation = nil } }""",
        """            }
            _geo
            .transaction { if $0.animation != Self.morph { $0.animation = nil } }""",
        "ScreenLiveView final _geo",
    )
    replace_once(
        screen_live,
        """                stageCanvas(fit: fit, viewport: viewport)""",
        """                let _s1 = stageCanvas(fit: fit, viewport: viewport)""",
        "ScreenLiveView _s1",
    )
    replace_once(
        screen_live,
        """                .frame(width: g.room.width, height: g.room.height)""",
        """                let _s2 = _s1
                .frame(width: g.room.width, height: g.room.height)""",
        "ScreenLiveView _s2",
    )
    replace_once(
        screen_live,
        """                .overlay(alignment: .topLeading) {
                    stageTouchOverlay""",
        """                let _s3 = _s2
                .overlay(alignment: .topLeading) {
                    stageTouchOverlay""",
        "ScreenLiveView _s3",
    )
    replace_once(
        screen_live,
        """                .onChange(of: modeSig, initial: true)""",
        """                let _s4 = _s3
                .onChange(of: modeSig, initial: true)""",
        "ScreenLiveView _s4",
    )
    replace_once(
        screen_live,
        """                .onChange(of: live.keyboardShown)""",
        """                _s4
                .onChange(of: live.keyboardShown)""",
        "ScreenLiveView final _s4",
    )

    # 11. ThreadsView.swift: split threadList into opaque properties & two small toolbars
    threads = alma / "Threads/ThreadsView.swift"
    narrow_menu = """                    Menu {
                        Button { showSettings = true } label: { Label("Settings", systemImage: "gearshape") }
                        devicesMenu
                        if app.hasScreen() {
                            Button {
                                Haptics.selection()
                                desktop = ScreenLiveModel(app: app)
                            } label: {
                                Label("Control Computer", systemImage: "display")
                            }
                            .disabled(!app.status.isOnline)
                        }
                        Button {
                            if Self.folds { DuoHomeController.current?.toggleSidebar() } else { withAnimation(Motion.snappy) { columns = .detailOnly } }
                        } label: {
                            Label("Hide Sidebar", systemImage: "sidebar.left")
                        }
                    } label: {
                        SettingsBarLabel()
                    }
                    .accessibilityLabel("Settings")"""
    narrow_menu_prop = "\n".join(line[12:] for line in narrow_menu.splitlines())
    replace_once(
        threads,
        """    private var threadList: some View {
        almaListBody""",
        f"""    private var narrowBarSettingsMenu: some View {{
{narrow_menu_prop}
    }}

    private var threadListPart1: some View {{
        let _s1 = almaListBody""",
        "ThreadsView narrowBarSettingsMenu + threadListPart1",
    )
    replace_once(
        threads,
        """            openRequestedThread()
        }
        .onChange(of: app.requestedThreadId)""",
        """            openRequestedThread()
        }
        return _s1
        .onChange(of: app.requestedThreadId)""",
        "ThreadsView threadListPart1 return _s1",
    )
    replace_once(
        threads,
        """        .navigationBarTitleDisplayMode(.inline)
        .cut()
        .toolbar {
            // With no chat open""",
        """        .navigationBarTitleDisplayMode(.inline)
        .cut()
    }

    private var threadListPart2: some View {
        let _tb1 = narrowBar && !toolsBeside && !listRaised
        let _tb2 = !_tb1 && rail && !narrowBar && !listRaised
        let _tb3 = !_tb1 && !_tb2 && split && !narrowBar && !listRaised
        let _tb4 = !_tb1 && !_tb2 && !_tb3 && !split && !sidebarLike
        let _t1a = threadListPart1
        .toolbar {
            // With no chat open""",
        "ThreadsView threadListPart2 start + _t1a",
    )
    replace_once(
        threads,
        narrow_menu,
        "                    narrowBarSettingsMenu",
        "ThreadsView extract narrowBarSettingsMenu",
    )
    replace_once(
        threads,
        """            if narrowBar, !toolsBeside, !listRaised {""",
        """            if _tb1 {""",
        "ThreadsView _tb1",
    )
    replace_once(
        threads,
        """            } else if rail, !narrowBar, !listRaised {""",
        """            }
        }
        let _t1b = _t1a
        .toolbar {
            if _tb2 {""",
        "ThreadsView split _t1b",
    )
    replace_once(
        threads,
        """            } else if split, !narrowBar, !listRaised {""",
        """            }
        }
        let _t1c = _t1b
        .toolbar {
            if _tb3 {""",
        "ThreadsView split _t1c",
    )
    replace_once(
        threads,
        """            } else if !split, !sidebarLike {""",
        """            }
        }
        let _t1d = _t1c
        .toolbar {
            if _tb4 {""",
        "ThreadsView split _t1d",
    )
    replace_once(
        threads,
        """                if herdrShown, #available(iOS 26.0, *) {
                    ToolbarSpacer(.fixed, placement: .topBarTrailing)
                }
            }
            if sidebarLike, !headerInPage {""",
        """            }
        }
        let _t1 = _t1d
        .toolbar {
            if _tb4, herdrShown, #available(iOS 26.0, *) {
                ToolbarSpacer(.fixed, placement: .topBarTrailing)
            }
        }
        let _t2 = _t1
        .toolbar {
            if sidebarLike, !headerInPage {""",
        "ThreadsView split _t1 spacer + _t2",
    )
    replace_once(
        threads,
        """        .toolbar(headerInPage || listRaised ? .hidden : .automatic, for: .navigationBar)""",
        """        let _t3 = _t2
        .toolbar(headerInPage || listRaised ? .hidden : .automatic, for: .navigationBar)""",
        "ThreadsView _t3",
    )
    replace_once(
        threads,
        """        .onAppear(perform: devPick)""",
        """        return _t3
        .onAppear(perform: devPick)""",
        "ThreadsView threadListPart2 return _t3",
    )
    replace_once(
        threads,
        """        .background(RailProbe(rail: $rail))
        .cut()
        .modifier(ListTop(apart: inSidebar) {""",
        """        .background(RailProbe(rail: $rail))
        .cut()
    }

    private var threadListPart3: some View {
        threadListPart2
        .modifier(ListTop(apart: inSidebar) {""",
        "ThreadsView threadListPart3 start",
    )
    replace_once(
        threads,
        """        .sheet(item: Binding(get: { app.pendingShare }, set: { if $0 == nil { app.pendingShare = nil } })) { p in""",
        """    }

    private var threadList: some View {
        let shareBinding = Binding(get: { app.pendingShare }, set: { if $0 == nil { app.pendingShare = nil } })
        let botsErrBinding = Binding(get: { botsError != nil }, set: { if !$0 { botsError = nil } })
        let _s7 = threadListPart3
        .sheet(item: shareBinding) { p in""",
        "ThreadsView threadList start + shareBinding",
    )
    replace_once(
        threads,
        """        .alert(botsError ?? "", isPresented: Binding(get: { botsError != nil }, set: { if !$0 { botsError = nil } })) {""",
        """        .alert(botsError ?? "", isPresented: botsErrBinding) {""",
        "ThreadsView botsErrBinding",
    )
    replace_once(
        threads,
        """        .apartSheet(item: $newRoom) { r in""",
        """        return _s7
        .apartSheet(item: $newRoom) { r in""",
        "ThreadsView final return _s7",
    )

    # 12. ModelPickerView.swift: avoid bare @MainActor method refs triggering Swift 6.2 IRGen crash
    model_picker = alma / "Chat/ModelPickerView.swift"
    replace_once(
        model_picker,
        """                    EffortPage(model: s.name, levels: Self.levels(s), selection: effort, onSelect: setEffort,
                               speed: s.fast ? Binding(get: { speed }, set: setSpeed) : nil, ultrafast: s.ultrafast, done: { dismiss() })""",
        """                    EffortPage(model: s.name, levels: Self.levels(s), selection: effort, onSelect: { setEffort($0) },
                               speed: s.fast ? Binding(get: { speed }, set: { setSpeed($0) }) : nil, ultrafast: s.ultrafast, done: { dismiss() })""",
        "ModelPickerView EffortPage closures",
    )
    replace_once(
        model_picker,
        "        SpeedRow(speed: Binding(get: { speed }, set: setSpeed), ultrafast: selected?.ultrafast == true)",
        "        SpeedRow(speed: Binding(get: { speed }, set: { setSpeed($0) }), ultrafast: selected?.ultrafast == true)",
        "ModelPickerView SpeedRow closure",
    )

    # 13. SideChatPage.swift: avoid bare @MainActor method ref triggering Swift 6.2 IRGen crash
    replace_once(
        alma / "Chat/SideChatPage.swift",
        'Toggle("Can run commands", isOn: Binding(get: { model.side?.canRun ?? false }, set: flip))',
        'Toggle("Can run commands", isOn: Binding(get: { model.side?.canRun ?? false }, set: { flip($0) }))',
        "SideChatPage flip closure",
    )

    # 14. BubbleHandover.swift: Swift 6.2 TimelineView inference & ambiguous Text.font(.message)
    bubble_handover = alma / "Agents/BubbleHandover.swift"
    replace_once(
        bubble_handover,
        """    var body: some View {
        TimelineView(.animation) { context in
            let _ = { if let now = handover.end(of: move) { end.seen = now } }()
            let time = clock.tick(context.date.timeIntervalSinceReferenceDate, found: end.seen != nil)
            let look = end.seen.map { look(to: $0, time.p) } ?? move.from
            let _ = handover.note(move.id, look)
            let origin = layer.drawn?.origin ?? .zero
            BubbleHandoverFrame(text: move.text, look: look)
                .opacity(time.alpha)
                .offset(x: look.box.minX - origin.x, y: look.box.minY - origin.y)
                .onChange(of: time.landed) { _, landed in
                    if landed { handover.land(move.id) }
                }
        }
    }""",
        """    var body: some View {
        TimelineView(.animation) { context in
            frame(at: context.date)
        }
    }

    private func frame(at date: Date) -> some View {
        if let now = handover.end(of: move) { end.seen = now }
        let time = clock.tick(date.timeIntervalSinceReferenceDate, found: end.seen != nil)
        let currentLook = end.seen.map { look(to: $0, time.p) } ?? move.from
        handover.note(move.id, currentLook)
        let origin = layer.drawn?.origin ?? .zero
        return BubbleHandoverFrame(text: move.text, look: currentLook)
            .opacity(time.alpha)
            .offset(x: currentLook.box.minX - origin.x, y: currentLook.box.minY - origin.y)
            .onChange(of: time.landed) { _, landed in
                if landed { handover.land(move.id) }
            }
    }""",
        "BubbleHandover TimelineView body",
    )
    replace_once(
        bubble_handover,
        """                .opacity((1 - t * t) * (1 - bare * bare))""",
        """                .opacity(Double((1 - t * t) * (1 - bare * bare)))""",
        "BubbleHandover opacity 1",
    )
    replace_once(
        bubble_handover,
        """                .opacity((1 - (1 - t) * (1 - t)) * (1 - bare * bare))""",
        """                .opacity(Double((1 - (1 - t) * (1 - t)) * (1 - bare * bare)))""",
        "BubbleHandover opacity 2",
    )
    replace_once(
        bubble_handover,
        """                Text(text)
                    .font(.message)
                    .foregroundStyle(Color(uiColor: .label))""",
        """                (Text(text).font(.message) as Text)
                    .foregroundStyle(Color(uiColor: .label))""",
        "BubbleHandover Text.font(.message)",
    )
    replace_once(
        bubble_handover,
        """                    .opacity(1 - (1 - bare) * (1 - bare))""",
        """                    .opacity(Double(1 - (1 - bare) * (1 - bare)))""",
        "BubbleHandover opacity 3",
    )
    replace_once(
        bubble_handover,
        """                Color.clear.floatingChrome(pill, interactive: false).opacity(t * look.filled)""",
        """                Color.clear.floatingChrome(pill, interactive: false).opacity(Double(t * look.filled))""",
        "BubbleHandover opacity 4",
    )
    replace_once(
        bubble_handover,
        """                pill.fill(Theme.Bubble.user).opacity((1 - t) * look.filled)""",
        """                pill.fill(Theme.Bubble.user).opacity(Double((1 - t) * look.filled))""",
        "BubbleHandover opacity 5",
    )

    print("All patches applied successfully.")


if __name__ == "__main__":
    main()
