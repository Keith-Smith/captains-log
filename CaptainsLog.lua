-- CaptainsLog: Background Data-Logger and Journal (Chat Logging & Trigger Support)
local ADDON_NAME, core = ...

-- Enhanced Context Helper
local function GetContext()
    local inInstance, instanceType = IsInInstance()
    local zoneName = GetRealZoneText() or "Unknown Zone"
    local subZoneName = GetMinimapZoneText() or "Unknown SubZone"
    
    -- If inside a dungeon or raid instance, retrieve specific instance name
    if inInstance then
        local instanceInfoName = GetInstanceInfo()
        if instanceInfoName and instanceInfoName ~= "" then
            zoneName = instanceInfoName
        end
    end

    return {
        timestamp = date("%Y-%m-%d %H:%M:%S"),
        zone = zoneName,
        subZone = subZoneName,
        inGroup = IsInGroup(),
        inInstance = inInstance
    }
end

-- Create main event listening frame
local frame = CreateFrame("Frame")

-- Event Registration: Quests, Chat (Party, Instance, Say, NPC), Movies & Addon Lifecycle
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("QUEST_ACCEPTED")
frame:RegisterEvent("QUEST_TURNED_IN")
frame:RegisterEvent("QUEST_REMOVED")
frame:RegisterEvent("CHAT_MSG_SAY")
frame:RegisterEvent("CHAT_MSG_PARTY")
frame:RegisterEvent("CHAT_MSG_PARTY_LEADER")
frame:RegisterEvent("CHAT_MSG_INSTANCE_CHAT")
frame:RegisterEvent("CHAT_MSG_INSTANCE_CHAT_LEADER")
frame:RegisterEvent("CHAT_MSG_MONSTER_SAY")
frame:RegisterEvent("CHAT_MSG_MONSTER_YELL")
frame:RegisterEvent("PLAY_MOVIE")

-- State tracking & Session Quest Cache
local recentlyCompletedQuests = {}
local SessionQuestCache = {}

-- Helper function to refresh the entire active quest log cache
local function UpdateActiveQuestsCache()
    local numEntries = C_QuestLog.GetNumQuestLogEntries()
    for index = 1, numEntries do
        local questInfo = C_QuestLog.GetInfo(index)
        if questInfo and not questInfo.isHeader and not questInfo.isBounty then
            local questTitle = questInfo.title
            local questID = questInfo.questID
            if questID and questTitle then
                SessionQuestCache[questID] = questTitle
            end
        end
    end
end

-- Robust multi-tier quest title lookup
local function GetQuestTitle(questID, passedTitle)
    if passedTitle and passedTitle ~= "" then
        return passedTitle
    end
    if questID and SessionQuestCache[questID] then
        return SessionQuestCache[questID]
    end
    if questID then
        local apiTitle = C_QuestLog.GetTitleForQuestID(questID)
        if apiTitle and apiTitle ~= "" then
            return apiTitle
        end
        if QuestUtils_GetQuestName then
            local utilTitle = QuestUtils_GetQuestName(questID)
            if utilTitle and utilTitle ~= "" then
                return utilTitle
            end
        end
    end
    return "Unknown Quest (" .. tostring(questID) .. ")"
end

-- Helper to extract Class & Spec metadata from Player GUID for Party & Instance Chat
local function GetPlayerMetadataString(sender, guid)
    local senderName = strsplit("-", sender or "")
    if senderName == "" then senderName = sender or "PartyMember" end

    local className = nil
    local specName = nil

    if guid and guid ~= "" then
        -- 1. Lookup class name via GUID
        local localizedClass, englishClass = GetPlayerInfoByGUID(guid)
        className = localizedClass or englishClass

        -- 2. Lookup specialization name
        if guid == UnitGUID("player") or senderName == UnitName("player") then
            local specIndex = GetSpecialization()
            if specIndex then
                local _, name = GetSpecializationInfo(specIndex)
                specName = name
            end
        else
            -- Check party and raid units for GUID match
            local isRaid = IsInRaid()
            local count = isRaid and 40 or 4
            local prefix = isRaid and "raid" or "party"

            for i = 1, count do
                local unit = prefix .. i
                if UnitGUID(unit) == guid then
                    local specID = GetInspectSpecialization(unit)
                    if specID and specID > 0 then
                        local _, name = GetSpecializationInfoByID(specID)
                        specName = name
                    end
                    break
                end
            end
        end
    end

    -- Format result: "Keisu (Holy Paladin)" or "Keisu (Paladin)" or "Keisu"
    if specName and className then
        return string.format("%s (%s %s)", senderName, specName, className)
    elseif className then
        return string.format("%s (%s)", senderName, className)
    else
        return senderName
    end
end

local function LogQuestEvent(eventType, questID, questTitle)
    local resolvedTitle = GetQuestTitle(questID, questTitle)
    
    local entry = {
        event_type = eventType,
        quest_id = questID,
        quest_title = resolvedTitle,
        context = GetContext()
    }
    
    table.insert(CaptainsLogDB, entry)

    -- Live update GUI if open
    local uiFrame = core.CaptainsLogFrame or _G.CaptainsLogFrame
    if uiFrame and uiFrame:IsShown() and uiFrame.UpdateLogContent then
        uiFrame:UpdateLogContent()
    end
end

-- Helper function to log non-quest events (Chat, Cutscenes, Manual Journal)
local function LogGenericEvent(eventType, payloadText)
    local entry = {
        event_type = eventType,
        text = payloadText,
        context = GetContext()
    }
    
    table.insert(CaptainsLogDB, entry)

    -- Live update GUI if open
    local uiFrame = core.CaptainsLogFrame or _G.CaptainsLogFrame
    if uiFrame and uiFrame:IsShown() and uiFrame.UpdateLogContent then
        uiFrame:UpdateLogContent()
    end
end

-- Main Event Dispatcher
frame:SetScript("OnEvent", function(self, event, ...)
    if event == "ADDON_LOADED" then
        local loadedAddon = ...
        if loadedAddon == ADDON_NAME then
            CaptainsLogDB = CaptainsLogDB or {}
            CaptainsLogDB.summaries = CaptainsLogDB.summaries or {}
            
            -- Merge live AI stories from CaptainsLogData (AI Companion live data bridge)
            if CaptainsLogData and CaptainsLogData.summaries and #CaptainsLogData.summaries > 0 then
                local existingMap = {}
                for _, s in ipairs(CaptainsLogDB.summaries) do
                    if s.id then existingMap[s.id] = true end
                    if s.title and s.timestamp then existingMap[s.title .. "_" .. s.timestamp] = true end
                end

                for _, s in ipairs(CaptainsLogData.summaries) do
                    local key1 = s.id
                    local key2 = (s.title or "") .. "_" .. (s.timestamp or "")
                    if not existingMap[key1] and not existingMap[key2] then
                        table.insert(CaptainsLogDB.summaries, s)
                    end
                end
            end

            -- Automatically enable WoW Chat Logging to Logs/WoWChatLog.txt
            if LoggingChat then
                LoggingChat(true)
            end

            UpdateActiveQuestsCache()
            print("|cFF00FF00CaptainsLog|r: Session quest cache & chat logging enabled. Type /clog to open journal.")
        end

    elseif event == "PLAYER_ENTERING_WORLD" then
        -- Sweep quest log upon logging into world to ensure pre-existing quests are cached
        UpdateActiveQuestsCache()

    elseif event == "QUEST_ACCEPTED" then
        local arg1, arg2 = ...
        local questID = arg2 or arg1
        local questTitle = GetQuestTitle(questID, nil)

        if questID then
            if questTitle and not questTitle:find("Unknown Quest") then
                SessionQuestCache[questID] = questTitle
            end
            LogQuestEvent("Accepted", questID, questTitle)
        end

    elseif event == "QUEST_TURNED_IN" then
        local questID, xpReward, moneyReward = ...
        local questTitle = GetQuestTitle(questID, nil)
        
        -- Mark as recently completed to prevent QUEST_REMOVED from logging an abandon
        recentlyCompletedQuests[questID] = true
        
        LogQuestEvent("Completed", questID, questTitle)

    elseif event == "QUEST_REMOVED" then
        local questID = ...
        local questTitle = GetQuestTitle(questID, nil)
        
        if recentlyCompletedQuests[questID] then
            recentlyCompletedQuests[questID] = nil
        else
            -- It was abandoned or dropped: Log using resolved title
            LogQuestEvent("Abandoned", questID, questTitle)
        end
        
        -- Clean up cache entry
        SessionQuestCache[questID] = nil

    elseif event == "CHAT_MSG_MONSTER_SAY" or event == "CHAT_MSG_MONSTER_YELL" then
        local message, sender = ...
        local npcName = sender or "Unknown NPC"
        local formattedText = npcName .. ": " .. tostring(message or "")
        LogGenericEvent("NPC DIALOG", formattedText)

    elseif event == "CHAT_MSG_PARTY" or event == "CHAT_MSG_PARTY_LEADER" or event == "CHAT_MSG_INSTANCE_CHAT" or event == "CHAT_MSG_INSTANCE_CHAT_LEADER" then
        -- Argument 12 (arg12) in chat payload is the sender's GUID
        local message, sender, _, _, _, _, _, _, _, _, _, guid = ...
        local playerMeta = GetPlayerMetadataString(sender, guid)
        local formattedText = playerMeta .. ": " .. tostring(message or "")
        
        local tag = "PARTY CHAT"
        if event == "CHAT_MSG_INSTANCE_CHAT" or event == "CHAT_MSG_INSTANCE_CHAT_LEADER" then
            tag = "INSTANCE CHAT"
        end
        
        LogGenericEvent(tag, formattedText)

    elseif event == "CHAT_MSG_SAY" then
        local message, sender = ...
        local playerName = UnitName("player")
        local senderName = strsplit("-", sender or "")
        
        -- ANTI-SPAM FILTER: Only log /say messages sent by the local player character
        if senderName == playerName or sender == playerName then
            local formattedText = playerName .. ": " .. tostring(message or "")
            LogGenericEvent("PLAYER SAY", formattedText)
        end

    elseif event == "PLAY_MOVIE" then
        local movieID = ...
        -- NOTE: External web export tools can query this movieID against Wowhead/WoW API for lore summaries
        local formattedText = "Played Cutscene ID: " .. tostring(movieID or "Unknown")
        LogGenericEvent("CUTSCENE", formattedText)
    end
end)

-- Slash Commands
SLASH_CAPTAINSLOG1 = "/clog"
SlashCmdList["CAPTAINSLOG"] = function(msg)
    local command, rest = msg:match("^(%S*)%s*(.-)$")
    local uiFrame = core.CaptainsLogFrame or _G.CaptainsLogFrame
    
    if command == "add" and rest ~= "" then
        local entry = {
            event_type = "Journal",
            text = rest,
            context = GetContext()
        }
        table.insert(CaptainsLogDB, entry)
        print("|cFF00FF00CaptainsLog:|r Journal entry added.")

        if uiFrame and uiFrame:IsShown() and uiFrame.UpdateLogContent then
            uiFrame:UpdateLogContent()
        end

    elseif command == "trigger" and rest ~= "" then
        print("<CLOG_TRIGGER: " .. rest:upper() .. ">")

    elseif command == "summary" then
        print("<CLOG_TRIGGER: DUNGEON_SUMMARY>")

    elseif command == "test" then
        CaptainsLogDB = CaptainsLogDB or {}
        CaptainsLogDB.summaries = CaptainsLogDB.summaries or {}
        table.insert(CaptainsLogDB.summaries, {
            id = time(),
            title = "The Blood Furnace",
            timestamp = date("%Y-%m-%d %H:%M:%S"),
            category = "DUNGEON_SUMMARY",
            narrative = "Wind whispers like drunken monks after a feast, the stench of fresh carnage still clinging to the air like cheap ale. We emerge from the bowels of the Blood Furnace, legs like lead but spirits lighter. The whispers of corruption silenced, the demonic taint purged from this cursed tower.\n\nLet me tell you, that Blood Furnace was a stinker. Half the time I was dodging Shadowmoon Warlocks casting their cheesy spells, the rest was dealing with those blasted cannon-fodders. And don't get me started on Keli'dan the Breaker. That wino was snapping spells like a madman, and his staff was about as useful as a wet noodle.\n\nBut we got the job done, and that's what matters. Now, I just gotta find a way to scrub this mud off my armor and get some rest before the next gig. The Blood Furnace stands no more!"
        })
        print("|cFF00FF00CaptainsLog:|r Test AI Chronicle added to database.")
        if uiFrame then
            uiFrame:Show()
            if uiFrame.UpdateSummaryContent then
                uiFrame:UpdateSummaryContent()
            end
        end
        
    elseif command == "read" or command == "" then
        if uiFrame then
            uiFrame:Show()
            if uiFrame.UpdateLogContent then
                uiFrame:UpdateLogContent()
            end
        else
            print("|cFF00FF00CaptainsLog:|r UI Frame unavailable.")
        end
        
    else
        print("|cFF00FF00CaptainsLog:|r Usage:")
        print("  /clog            - Open the Captain's Log window.")
        print("  /clog test       - Populate a test AI Chronicle entry.")
        print("  /clog add <text> - Add a manual journal entry.")
        print("  /clog summary    - Trigger an AI dungeon summary event.")
        print("  /clog trigger <type> - Trigger a custom AI event.")
        print("  /clog read       - Open the Captain's Log window.")
    end
end
