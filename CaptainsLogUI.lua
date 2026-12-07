-- CaptainsLogUI.lua
-- Dual-Tab Journal Interface (Event Logs & AI Chronicles Narrative Reader)
local addonName, core = ...

-------------------------------------------------------------------------------
-- STATE MANAGEMENT & POPUP REGISTRATION
-------------------------------------------------------------------------------
local CollapsedState = {}
local ActiveTab = 1 -- 1: Event Logs, 2: AI Chronicles

StaticPopupDialogs["CAPTAINSLOG_CONFIRM_DELETE"] = {
    text = "Are you sure you want to delete this log entry?",
    button1 = "Yes",
    button2 = "No",
    OnAccept = function(self, data)
        local targetIndex = data
        if targetIndex and CaptainsLogDB and CaptainsLogDB[targetIndex] then
            table.remove(CaptainsLogDB, targetIndex)
            if CaptainsLogFrame and CaptainsLogFrame.UpdateLogContent then
                CaptainsLogFrame:UpdateLogContent()
            end
        end
    end,
    timeout = 0,
    whileDead = true,
    hideOnEscape = true,
    preferredIndex = 3,
}

-------------------------------------------------------------------------------
-- 1. MAIN BASE FRAME (Parchment & Dark Wood/Leather Styling)
-------------------------------------------------------------------------------
local CaptainsLogFrame = CreateFrame("Frame", "CaptainsLogFrame", UIParent)
CaptainsLogFrame:SetSize(620, 720)
CaptainsLogFrame:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
CaptainsLogFrame:Hide()

-- Bright Parchment Background Layer
local bgTex = CaptainsLogFrame:CreateTexture(nil, "BACKGROUND")
bgTex:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal")
bgTex:SetAllPoints(CaptainsLogFrame)
bgTex:SetTexCoord(0.0, 1.0, 0.0, 1.0)
bgTex:SetVertexColor(1.0, 0.99, 0.95, 0.98)
CaptainsLogFrame.bgTex = bgTex

-- Dark Leather/Wood Outer Border Frame
local border = CreateFrame("Frame", nil, CaptainsLogFrame, "BackdropTemplate")
border:SetAllPoints(CaptainsLogFrame)
border:SetBackdrop({
    edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
    edgeSize = 16,
    insets = { left = 4, right = 4, top = 4, bottom = 4 }
})
border:SetBackdropBorderColor(0.2, 0.12, 0.05, 0.95)

-- Global & Namespace Registration
_G["CaptainsLogFrame"] = CaptainsLogFrame
core.CaptainsLogFrame = CaptainsLogFrame
table.insert(UISpecialFrames, "CaptainsLogFrame")

-- Enable Dragging
CaptainsLogFrame:SetMovable(true)
CaptainsLogFrame:EnableMouse(true)
CaptainsLogFrame:RegisterForDrag("LeftButton")
CaptainsLogFrame:SetScript("OnDragStart", CaptainsLogFrame.StartMoving)
CaptainsLogFrame:SetScript("OnDragStop", CaptainsLogFrame.StopMovingOrSizing)

-------------------------------------------------------------------------------
-- 2. HEADER BAR & PLAYER PORTRAIT
-------------------------------------------------------------------------------
local headerBar = CaptainsLogFrame:CreateTexture(nil, "ARTWORK")
headerBar:SetHeight(44)
headerBar:SetPoint("TOPLEFT", CaptainsLogFrame, "TOPLEFT", 6, -6)
headerBar:SetPoint("TOPRIGHT", CaptainsLogFrame, "TOPRIGHT", -6, -6)
headerBar:SetColorTexture(0.16, 0.10, 0.04, 0.95)

-- Circular Player Portrait Frame
local portraitFrame = CreateFrame("Frame", nil, CaptainsLogFrame)
portraitFrame:SetSize(36, 36)
portraitFrame:SetPoint("LEFT", headerBar, "LEFT", 10, 0)

local portraitTex = portraitFrame:CreateTexture(nil, "BACKGROUND")
portraitTex:SetSize(32, 32)
portraitTex:SetPoint("CENTER", portraitFrame, "CENTER", 0, 0)
CaptainsLogFrame.portraitTex = portraitTex

local portraitRing = portraitFrame:CreateTexture(nil, "OVERLAY")
portraitRing:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
portraitRing:SetSize(40, 40)
portraitRing:SetPoint("CENTER", portraitFrame, "CENTER", 5, -5)

local function RefreshPlayerPortrait()
    if CaptainsLogFrame.portraitTex then
        SetPortraitTexture(CaptainsLogFrame.portraitTex, "player")
    end
end

-- Window Title
local titleText = CaptainsLogFrame:CreateFontString(nil, "OVERLAY", "GameFontNormalMed3")
titleText:SetPoint("LEFT", portraitFrame, "RIGHT", 12, 0)
titleText:SetText("CAPTAIN'S LOG JOURNAL")
titleText:SetTextColor(0.98, 0.94, 0.88, 1.0)
CaptainsLogFrame.TitleText = titleText

-- Main Window Close Button
local closeButton = CreateFrame("Button", nil, CaptainsLogFrame, "UIPanelCloseButton")
closeButton:SetPoint("RIGHT", headerBar, "RIGHT", -4, 0)
closeButton:SetScript("OnClick", function()
    CaptainsLogFrame:Hide()
end)
CaptainsLogFrame.CloseButton = closeButton

-------------------------------------------------------------------------------
-- 3. CONTAINER FRAMES (EventLogContainer & ChroniclesContainer)
-------------------------------------------------------------------------------
-- EventLogContainer (Tab 1 Wrapper Frame)
local EventLogContainer = CreateFrame("Frame", "CaptainsLogEventLogContainer", CaptainsLogFrame)
EventLogContainer:SetPoint("TOPLEFT", CaptainsLogFrame, "TOPLEFT", 26, -92)
EventLogContainer:SetPoint("BOTTOMRIGHT", CaptainsLogFrame, "BOTTOMRIGHT", -40, 52)

local scrollFrame = CreateFrame("ScrollFrame", "CaptainsLogScrollFrame", EventLogContainer, "UIPanelScrollFrameTemplate")
scrollFrame:SetAllPoints(EventLogContainer)

local scrollChild = CreateFrame("Frame", "CaptainsLogScrollChild", scrollFrame)
scrollChild:SetSize(scrollFrame:GetWidth() or 540, 1)
scrollFrame:SetScrollChild(scrollChild)

CaptainsLogFrame.EventLogContainer = EventLogContainer
CaptainsLogFrame.ScrollFrame = scrollFrame
CaptainsLogFrame.ScrollChild = scrollChild

-- ChroniclesContainer (Tab 2 Scrollable Parchment Reader)
local ChroniclesContainer = CreateFrame("ScrollFrame", "CaptainsLogChroniclesContainer", CaptainsLogFrame, "UIPanelScrollFrameTemplate")
ChroniclesContainer:SetPoint("TOPLEFT", CaptainsLogFrame, "TOPLEFT", 26, -92)
ChroniclesContainer:SetPoint("BOTTOMRIGHT", CaptainsLogFrame, "BOTTOMRIGHT", -40, 52)
ChroniclesContainer:Hide()

local chroniclesScrollChild = CreateFrame("Frame", "CaptainsLogChroniclesScrollChild", ChroniclesContainer)
chroniclesScrollChild:SetSize(ChroniclesContainer:GetWidth() or 540, 1)
ChroniclesContainer:SetScrollChild(chroniclesScrollChild)

CaptainsLogFrame.ChroniclesContainer = ChroniclesContainer
CaptainsLogFrame.ChroniclesScrollChild = chroniclesScrollChild

-------------------------------------------------------------------------------
-- 4. NAVIGATION TABS (Tab 1: Logs | Tab 2: Chronicles)
-------------------------------------------------------------------------------
local tabContainer = CreateFrame("Frame", nil, CaptainsLogFrame)
tabContainer:SetHeight(30)
tabContainer:SetPoint("TOPLEFT", headerBar, "BOTTOMLEFT", 20, -4)
tabContainer:SetPoint("TOPRIGHT", headerBar, "BOTTOMRIGHT", -20, -4)

local function CreateTabButton(name, label, id)
    local btn = CreateFrame("Button", name, tabContainer, "BackdropTemplate")
    btn:SetSize(130, 26)
    btn:SetBackdrop({
        bgFile = "Interface\\Buttons\\WHITE8X8",
        edgeFile = "Interface\\Buttons\\WHITE8X8",
        edgeSize = 1,
        insets = { left = 0, right = 0, top = 0, bottom = 0 }
    })
    
    local text = btn:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    text:SetPoint("CENTER", btn, "CENTER", 0, 0)
    text:SetText(label)
    btn.text = text
    btn.tabID = id

    return btn
end

local tab1 = CreateTabButton("CaptainsLogTab1", "Logs", 1)
tab1:SetPoint("LEFT", tabContainer, "LEFT", 0, 0)

local tab2 = CreateTabButton("CaptainsLogTab2", "Chronicles", 2)
tab2:SetPoint("LEFT", tab1, "RIGHT", 8, 0)

function CaptainsLogFrame:TabSwitch(tabID)
    ActiveTab = tabID
    if tabID == 1 then
        -- Active Tab 1: Logs
        tab1:SetBackdropColor(0.25, 0.16, 0.08, 0.95)
        tab1:SetBackdropBorderColor(0.96, 0.62, 0.04, 1.0)
        tab1.text:SetTextColor(0.98, 0.94, 0.88, 1.0)

        tab2:SetBackdropColor(0.12, 0.08, 0.04, 0.6)
        tab2:SetBackdropBorderColor(0.3, 0.2, 0.1, 0.8)
        tab2.text:SetTextColor(0.65, 0.55, 0.45, 1.0)

        EventLogContainer:Show()
        ChroniclesContainer:Hide()

        if self.UpdateLogContent then self:UpdateLogContent() end
    else
        -- Active Tab 2: Chronicles
        tab1:SetBackdropColor(0.12, 0.08, 0.04, 0.6)
        tab1:SetBackdropBorderColor(0.3, 0.2, 0.1, 0.8)
        tab1.text:SetTextColor(0.65, 0.55, 0.45, 1.0)

        tab2:SetBackdropColor(0.25, 0.16, 0.08, 0.95)
        tab2:SetBackdropBorderColor(0.96, 0.62, 0.04, 1.0)
        tab2.text:SetTextColor(0.98, 0.94, 0.88, 1.0)

        EventLogContainer:Hide()
        ChroniclesContainer:Show()

        if self.UpdateChroniclesContent then self:UpdateChroniclesContent() end
    end
end

tab1:SetScript("OnClick", function() CaptainsLogFrame:TabSwitch(1) end)
tab2:SetScript("OnClick", function() CaptainsLogFrame:TabSwitch(2) end)

-------------------------------------------------------------------------------
-- 5. BOTTOM ACTION BAR (Sync Journal Button)
-------------------------------------------------------------------------------
local bottomBar = CreateFrame("Frame", nil, CaptainsLogFrame)
bottomBar:SetHeight(38)
bottomBar:SetPoint("BOTTOMLEFT", CaptainsLogFrame, "BOTTOMLEFT", 6, 6)
bottomBar:SetPoint("BOTTOMRIGHT", CaptainsLogFrame, "BOTTOMRIGHT", -6, 6)

local syncButton = CreateFrame("Button", "CaptainsLogSyncButton", bottomBar, "UIPanelButtonTemplate")
syncButton:SetSize(130, 24)
syncButton:SetPoint("CENTER", bottomBar, "CENTER", 0, 0)
syncButton:SetText("Sync Journal")

syncButton:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:SetText("Sync Journal", 1, 0.82, 0)
    GameTooltip:AddLine("Reloads the UI to pull in new AI stories generated by the companion app.", 1, 1, 1, true)
    GameTooltip:Show()
end)

syncButton:SetScript("OnLeave", function(self)
    GameTooltip:Hide()
end)

syncButton:SetScript("OnClick", function()
    if C_UI and C_UI.Reload then
        C_UI.Reload()
    else
        ReloadUI()
    end
end)

local statusText = bottomBar:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
statusText:SetPoint("LEFT", bottomBar, "LEFT", 20, 0)
statusText:SetText("|cff8c6a27CaptainsLog v1.1 • Active|r")

-------------------------------------------------------------------------------
-- 6. FRAME POOLS (Event Logs & Chronicles Cards)
-------------------------------------------------------------------------------
local headerPool = CreateFramePool("Button", scrollChild, nil, function(pool, button)
    button:Hide()
    button:ClearAllPoints()
    if button.text then button.text:SetText("") end
end)

local entryPool = CreateFramePool("Frame", scrollChild, nil, function(pool, frame)
    frame:Hide()
    frame:ClearAllPoints()
    if frame.text then frame.text:SetText("") end
end)

local chroniclePool = CreateFramePool("Frame", chroniclesScrollChild, nil, function(pool, frame)
    frame:Hide()
    frame:ClearAllPoints()
    if frame.titleText then frame.titleText:SetText("") end
    if frame.metaText then frame.metaText:SetText("") end
    if frame.narrativeText then frame.narrativeText:SetText("") end
    if frame.bgBox then frame.bgBox:Hide() end
end)

-------------------------------------------------------------------------------
-- 7. TAB 1: EVENT LOGS ACCORDION RENDERING
-------------------------------------------------------------------------------
function CaptainsLogFrame:UpdateLogContent()
    headerPool:ReleaseAll()
    entryPool:ReleaseAll()

    local fontFile = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"

    if not CaptainsLogDB or #CaptainsLogDB == 0 then
        local emptyFrame = entryPool:Acquire()
        emptyFrame:SetWidth(scrollChild:GetWidth() - 20)
        emptyFrame:SetPoint("TOPLEFT", scrollChild, "TOPLEFT", 8, -12)

        if not emptyFrame.text then
            local fs = emptyFrame:CreateFontString(nil, "OVERLAY", "GameFontHighlightMedium")
            fs:SetFont(fontFile, 16, "")
            fs:SetShadowOffset(1, -1)
            fs:SetShadowColor(0, 0, 0, 0.35)
            fs:SetJustifyH("LEFT")
            fs:SetWordWrap(true)
            emptyFrame.text = fs
        end

        if emptyFrame.deleteBtn then emptyFrame.deleteBtn:Hide() end

        emptyFrame.text:ClearAllPoints()
        emptyFrame.text:SetPoint("TOPLEFT", emptyFrame, "TOPLEFT", 0, 0)
        emptyFrame.text:SetWidth(emptyFrame:GetWidth())
        emptyFrame.text:SetText("|cff3d2b1fNo event log entries recorded yet. Explore Azeroth or chat to record events.|r")
        emptyFrame:SetHeight(emptyFrame.text:GetStringHeight() + 10)
        emptyFrame:Show()

        scrollChild:SetHeight(70)
        return
    end

    local GroupedLogs = {}
    local GroupOrder = {}
    local GroupSeen = {}

    for i = #CaptainsLogDB, 1, -1 do
        local entry = CaptainsLogDB[i]
        if type(entry) == "table" and entry.event_type then
            local zoneName = (entry.context and entry.context.zone) or "General"
            if zoneName == "" then zoneName = "General" end
            local groupName = zoneName

            if not GroupedLogs[groupName] then GroupedLogs[groupName] = {} end

            table.insert(GroupedLogs[groupName], {
                entry = entry,
                dbIndex = i
            })

            if not GroupSeen[groupName] then
                GroupSeen[groupName] = true
                table.insert(GroupOrder, groupName)
            end
        end
    end

    local contentWidth = scrollFrame:GetWidth() - 20
    if contentWidth < 100 then contentWidth = 530 end
    scrollChild:SetWidth(contentWidth)

    local yOffset = -10

    for _, groupName in ipairs(GroupOrder) do
        local items = GroupedLogs[groupName]
        local isCollapsed = CollapsedState[groupName]

        local headerBtn = headerPool:Acquire()
        headerBtn:SetWidth(contentWidth)
        headerBtn:SetHeight(32)

        if not headerBtn.text then
            local fs = headerBtn:CreateFontString(nil, "OVERLAY", "GameFontNormalMed3")
            fs:SetFont(fontFile, 16, "")
            fs:SetShadowOffset(1, -1)
            fs:SetShadowColor(0, 0, 0, 0.4)
            fs:SetJustifyH("LEFT")
            headerBtn.text = fs
        end

        headerBtn.text:ClearAllPoints()
        headerBtn.text:SetPoint("LEFT", headerBtn, "LEFT", 6, 0)

        local indicator = isCollapsed and "|cff0284c7[+]|r" or "|cff22c55e[-]|r"
        headerBtn.text:SetText(string.format("%s |cff1a0e05%s|r |cff644a28(%d entries)|r", indicator, groupName, #items))

        headerBtn:SetScript("OnClick", function()
            CollapsedState[groupName] = not CollapsedState[groupName]
            CaptainsLogFrame:UpdateLogContent()
        end)

        headerBtn:ClearAllPoints()
        headerBtn:SetPoint("TOPLEFT", scrollChild, "TOPLEFT", 4, yOffset)
        headerBtn:Show()

        yOffset = yOffset - 36

        if not isCollapsed then
            for _, itemData in ipairs(items) do
                local entry = itemData.entry
                local dbIndex = itemData.dbIndex

                local entryFrame = entryPool:Acquire()
                local entryWidth = contentWidth - 24
                entryFrame:SetWidth(entryWidth)

                if not entryFrame.text then
                    local fs = entryFrame:CreateFontString(nil, "OVERLAY", "GameFontHighlightMedium")
                    fs:SetFont(fontFile, 15, "")
                    fs:SetShadowOffset(1, -1)
                    fs:SetShadowColor(0, 0, 0, 0.35)
                    fs:SetJustifyH("LEFT")
                    fs:SetWordWrap(true)
                    entryFrame.text = fs
                end

                if not entryFrame.deleteBtn then
                    local btn = CreateFrame("Button", nil, entryFrame, "UIPanelCloseButton")
                    btn:SetSize(22, 22)
                    entryFrame.deleteBtn = btn
                end

                entryFrame.deleteBtn:ClearAllPoints()
                entryFrame.deleteBtn:SetPoint("TOPRIGHT", entryFrame, "TOPRIGHT", 0, 0)
                entryFrame.deleteBtn:Show()

                entryFrame.deleteBtn:SetScript("OnClick", function()
                    StaticPopup_Show("CAPTAINSLOG_CONFIRM_DELETE", nil, nil, dbIndex)
                end)

                entryFrame.text:ClearAllPoints()
                entryFrame.text:SetPoint("TOPLEFT", entryFrame, "TOPLEFT", 4, 0)
                entryFrame.text:SetWidth(entryWidth - 28)

                local timeStr = (entry.context and entry.context.timestamp) or "Unknown Time"
                local subZoneStr = entry.context and entry.context.subZone
                local subZoneInfo = ""
                if subZoneStr and subZoneStr ~= "" and subZoneStr ~= groupName then
                    subZoneInfo = " • " .. subZoneStr
                end
                if entry.context and entry.context.inGroup then
                    subZoneInfo = subZoneInfo .. " [Party]"
                end

                local headerStr = string.format("|cff1a0e05[%s%s]|r", timeStr, subZoneInfo)
                local bodyStr = ""

                if entry.event_type == "Journal" then
                    bodyStr = string.format("|cfff59e0bJOURNAL ENTRY:|r |cff000000%s|r", entry.text or "")
                elseif entry.event_type == "Accepted" then
                    bodyStr = string.format("|cff2563ebQUEST ACCEPTED:|r |cff000000%s|r", entry.quest_title or "Unknown Quest")
                elseif entry.event_type == "Completed" then
                    bodyStr = string.format("|cff22c55eQUEST COMPLETED:|r |cff000000%s|r", entry.quest_title or "Unknown Quest")
                elseif entry.event_type == "Abandoned" then
                    bodyStr = string.format("|cffef4444QUEST ABANDONED:|r |cff000000%s|r", entry.quest_title or "Unknown Quest")
                elseif entry.event_type == "NPC DIALOG" then
                    bodyStr = string.format("|cff9333eaNPC DIALOG:|r |cff000000%s|r", entry.text or "")
                elseif entry.event_type == "PARTY CHAT" then
                    bodyStr = string.format("|cff0284c7PARTY CHAT:|r |cff000000%s|r", entry.text or "")
                elseif entry.event_type == "INSTANCE CHAT" then
                    bodyStr = string.format("|cff0284c7INSTANCE CHAT:|r |cff000000%s|r", entry.text or "")
                elseif entry.event_type == "PLAYER SAY" then
                    bodyStr = string.format("|cff16a34aPLAYER SAY:|r |cff000000%s|r", entry.text or "")
                elseif entry.event_type == "CUTSCENE" then
                    bodyStr = string.format("|cffd97706CUTSCENE:|r |cff000000%s|r", entry.text or "")
                else
                    bodyStr = string.format("|cff1a0e05%s:|r |cff000000%s|r", tostring(entry.event_type), tostring(entry.quest_title or entry.text))
                end

                entryFrame.text:SetText(headerStr .. "\n" .. bodyStr)

                entryFrame:ClearAllPoints()
                entryFrame:SetPoint("TOPLEFT", scrollChild, "TOPLEFT", 24, yOffset)
                entryFrame:Show()

                local textHeight = entryFrame.text:GetStringHeight()
                if not textHeight or textHeight < 14 then textHeight = 36 end
                local frameHeight = textHeight + 14
                entryFrame:SetHeight(frameHeight)

                yOffset = yOffset - (frameHeight + 10)
            end
        end
    end

    scrollChild:SetHeight(math.abs(yOffset) + 20)
end

-------------------------------------------------------------------------------
-- 8. TAB 2: AI CHRONICLES HIGH-CONTRAST READABILITY READER
-------------------------------------------------------------------------------
function CaptainsLogFrame:UpdateChroniclesContent()
    chroniclePool:ReleaseAll()

    local fontFile = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"
    local contentWidth = ChroniclesContainer:GetWidth() - 20
    if not contentWidth or contentWidth < 100 then contentWidth = 530 end
    chroniclesScrollChild:SetWidth(contentWidth)

    if not CaptainsLogDB then CaptainsLogDB = {} end
    if not CaptainsLogDB.summaries then CaptainsLogDB.summaries = {} end
    local summaries = CaptainsLogDB.summaries

    ---------------------------------------------------------------------------
    -- EMPTY STATE: Render a single centered card
    ---------------------------------------------------------------------------
    if not summaries or type(summaries) ~= "table" or #summaries == 0 then
        local emptyCard = chroniclePool:Acquire()
        emptyCard:SetWidth(contentWidth)
        emptyCard:SetPoint("TOPLEFT", chroniclesScrollChild, "TOPLEFT", 4, -20)

        if not emptyCard.bgBox then
            local box = CreateFrame("Frame", nil, emptyCard, "BackdropTemplate")
            box:SetAllPoints(emptyCard)
            box:SetBackdrop({
                bgFile = "Interface\\Buttons\\WHITE8X8",
                edgeFile = "Interface\\Buttons\\WHITE8X8",
                edgeSize = 1,
                insets = { left = 0, right = 0, top = 0, bottom = 0 }
            })
            box:SetBackdropColor(0.06, 0.05, 0.04, 0.94)
            box:SetBackdropBorderColor(0.96, 0.62, 0.04, 0.85)
            emptyCard.bgBox = box
        end
        emptyCard:SetFrameLevel(10)
        emptyCard.bgBox:SetFrameLevel(5)
        emptyCard.bgBox:Show()

        if not emptyCard.narrativeText then
            local fs = emptyCard:CreateFontString(nil, "OVERLAY")
            fs:SetFont(fontFile, 16, "")
            fs:SetJustifyH("CENTER")
            fs:SetWordWrap(true)
            emptyCard.narrativeText = fs
        end

        emptyCard.narrativeText:ClearAllPoints()
        emptyCard.narrativeText:SetPoint("TOPLEFT", emptyCard, "TOPLEFT", 16, -16)
        emptyCard.narrativeText:SetWidth(contentWidth - 32)
        emptyCard.narrativeText:SetText("|cffffffffNo chronicles have been penned yet.\n\nExplore Azeroth and generate a story.|r")
        emptyCard:Show()

        local h = emptyCard.narrativeText:GetStringHeight() or 40
        emptyCard:SetHeight(h + 32)
        chroniclesScrollChild:SetHeight(h + 60)
        return
    end

    ---------------------------------------------------------------------------
    -- POPULATED STATE: Render AI Chronicles with Solid Dark Backing Panels
    ---------------------------------------------------------------------------
    local yOffset = -12

    -- Iterate BACKWARDS through CaptainsLogDB.summaries so newest stories appear at top
    for i = #summaries, 1, -1 do
        local summary = summaries[i]
        if type(summary) == "table" then
            local cardFrame = chroniclePool:Acquire()
            cardFrame:SetWidth(contentWidth)
            cardFrame:SetFrameLevel(10) -- High frame level for font strings

            -- 1. Solid Translucent Dark Leather Backdrop Panel (Maximum Contrast)
            if not cardFrame.bgBox then
                local box = CreateFrame("Frame", nil, cardFrame, "BackdropTemplate")
                box:SetAllPoints(cardFrame)
                box:SetBackdrop({
                    bgFile = "Interface\\Buttons\\WHITE8X8",
                    edgeFile = "Interface\\Buttons\\WHITE8X8",
                    edgeSize = 1,
                    insets = { left = 0, right = 0, top = 0, bottom = 0 }
                })
                box:SetBackdropColor(0.06, 0.05, 0.04, 0.94) -- 94% Dark Charcoal/Leather
                box:SetBackdropBorderColor(0.96, 0.62, 0.04, 0.85) -- Warm Gold Border Line
                cardFrame.bgBox = box
            end

            -- Ensure backdrop is ALWAYS rendered underneath font strings
            cardFrame.bgBox:SetFrameLevel(5)
            cardFrame.bgBox:Show()

            -- 2. TITLE: Bright Gold (#FFD100) Header
            if not cardFrame.titleText then
                local fs = cardFrame:CreateFontString(nil, "OVERLAY")
                fs:SetFont(fontFile, 18, "")
                fs:SetShadowOffset(1, -1)
                fs:SetShadowColor(0, 0, 0, 0.8)
                fs:SetJustifyH("LEFT")
                cardFrame.titleText = fs
            end

            -- 3. METADATA: Crisp Slate Silver (#94A3B8) Metadata
            if not cardFrame.metaText then
                local fs = cardFrame:CreateFontString(nil, "OVERLAY")
                fs:SetFont(fontFile, 13, "")
                fs:SetJustifyH("LEFT")
                cardFrame.metaText = fs
            end

            -- 4. NARRATIVE: Pure Bright Warm White (#FFFFFF) Reader Text
            -- CRITICAL WOW API TEXT WRAPPING ANCHORING:
            -- 1. SetNonSpaceWrap(true): Prevents overflow.
            -- 2. SetWordWrap(true): Enables multi-paragraph book wrapping.
            -- 3. SetWidth(contentWidth - 28): Fixed width for GetStringHeight() accuracy.
            if not cardFrame.narrativeText then
                local fs = cardFrame:CreateFontString(nil, "OVERLAY")
                fs:SetFont(fontFile, 15, "")
                fs:SetShadowOffset(1, -1)
                fs:SetShadowColor(0, 0, 0, 0.7)
                fs:SetJustifyH("LEFT")
                fs:SetNonSpaceWrap(true)
                fs:SetWordWrap(true)
                cardFrame.narrativeText = fs
            end

            -- Extract & Sanitize raw entry fields
            local titleVal = summary.title or summary.name or summary.location or "Azerothian Chronicle"
            local timeVal = summary.timestamp or summary.date or "Recent Event"
            local catVal = summary.category or summary.type or "CHRONICLE"
            local narrativeVal = summary.narrative or summary.content or summary.text or ""

            -- Clean up any unparsed markdown headers (##, #, **) from raw text
            if narrativeVal and narrativeVal ~= "" then
                narrativeVal = narrativeVal:gsub("^%s*#+%s*", "")
                narrativeVal = narrativeVal:gsub("\n%s*#+%s*", "\n\n")
                narrativeVal = narrativeVal:gsub("%*%*", "")
            end

            -- Title Layout
            cardFrame.titleText:ClearAllPoints()
            cardFrame.titleText:SetPoint("TOPLEFT", cardFrame, "TOPLEFT", 14, -12)
            cardFrame.titleText:SetWidth(contentWidth - 28)
            cardFrame.titleText:SetText(string.format("|cffffd100%s|r", titleVal))

            -- Metadata Layout (Timestamp & Category in Slate Silver)
            cardFrame.metaText:ClearAllPoints()
            cardFrame.metaText:SetPoint("TOPLEFT", cardFrame.titleText, "BOTTOMLEFT", 0, -4)
            cardFrame.metaText:SetWidth(contentWidth - 28)
            cardFrame.metaText:SetText(string.format("|cff94a3b8[%s • %s]|r", timeVal, catVal))

            -- Narrative Layout (Pure Bright White Text on Solid Dark Backing)
            cardFrame.narrativeText:ClearAllPoints()
            cardFrame.narrativeText:SetPoint("TOPLEFT", cardFrame.metaText, "BOTTOMLEFT", 0, -10)
            cardFrame.narrativeText:SetWidth(contentWidth - 28)
            cardFrame.narrativeText:SetText(string.format("|cffffffff%s|r", narrativeVal))

            -- Anchor and Show Frame FIRST before calculating dynamic text height
            cardFrame:ClearAllPoints()
            cardFrame:SetPoint("TOPLEFT", chroniclesScrollChild, "TOPLEFT", 4, yOffset)
            cardFrame:Show()

            -- Calculate total dynamic height of narrative entry card
            local titleH = cardFrame.titleText:GetStringHeight() or 20
            local metaH = cardFrame.metaText:GetStringHeight() or 14
            local narrativeH = cardFrame.narrativeText:GetStringHeight() or 40

            local totalCardHeight = titleH + metaH + narrativeH + 34
            cardFrame:SetHeight(totalCardHeight)

            -- Advance vertical yOffset sequentially down scroll child with generous padding
            yOffset = yOffset - (totalCardHeight + 14)
        end
    end

    chroniclesScrollChild:SetHeight(math.abs(yOffset) + 40)
end

-- Backward compatibility alias
function CaptainsLogFrame:UpdateSummaryContent()
    self:UpdateChroniclesContent()
end

-------------------------------------------------------------------------------
-- 9. EVENT REGISTRATION & SHOW SCRIPT
-------------------------------------------------------------------------------
CaptainsLogFrame:SetScript("OnShow", function(self)
    RefreshPlayerPortrait()
    self:TabSwitch(ActiveTab or 1)
end)

RefreshPlayerPortrait()
