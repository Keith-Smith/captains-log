import React, { useState, useEffect } from 'react';

const API_BASE = 'http://localhost:5000/api';

// Curated Defaults if no SavedVariables detected
const DEFAULT_DUNGEONS = [
  { name: 'The Blood Furnace (Hellfire Citadel)', type: 'DUNGEON_SUMMARY', id: '3714', log: 'Defeated Keli\'dan the Breaker in Blood Furnace' },
  { name: 'The Botanica (Outland)', type: 'DUNGEON_SUMMARY', id: '3847', log: 'Cleared Warp Splinter in The Botanica' },
  { name: 'The Stonevault (Khaz Algar)', type: 'DUNGEON_SUMMARY', id: '14883', log: 'Purged the final Void Speaker in the Stonevault' },
];

const DEFAULT_QUESTS = [
  { name: 'The Tome of Divinity (Paladin Quest)', type: 'QUEST_COMPLETED', id: '1643', log: 'Turned in Tome of Divinity to Stormwind Cathedral' },
  { name: 'A Victory For the Horde (Onyxia)', type: 'QUEST_COMPLETED', id: '7484', log: 'Delivered Onyxia\'s Head to Orgrimmar' },
  { name: 'The Battle for Andorhal (Western Plaguelands)', type: 'QUEST_COMPLETED', id: '27159', log: 'Fought alongside Koltira in Andorhal' },
];

const DEFAULT_NPCS = [
  { name: 'Warp Splinter (Ancient of War Boss)', type: 'NPC_DIALOG', id: '17977', log: 'Engaged Warp Splinter in battle' },
  { name: 'Brother Wilhelm (Paladin Trainer)', type: 'NPC_DIALOG', id: '1642', log: 'Received holy paladin instructions from Brother Wilhelm' },
  { name: 'Highlord Tirion Fordring (Argent Crusade)', type: 'NPC_DIALOG', id: '31084', log: 'Consulted Tirion Fordring at Light\'s Hope Chapel' },
];

const DEFAULT_CHAPTERS = [
  { name: 'Harandar Chapter (3 Quests: Initiation Day, Roots Above All & Traditional Duties)', type: 'CHAPTER_SUMMARY', id: '90957', log: 'Completed Harandar Quest Chain Chapter' },
  { name: 'Western Plaguelands Chapter (Battle for Andorhal Chain)', type: 'CHAPTER_SUMMARY', id: '27159', log: 'Completed Andorhal Quest Chain Chapter' }
];

export default function App() {
  const [status, setStatus] = useState(null);
  const [entries, setEntries] = useState([]);
  const [connected, setConnected] = useState(false);

  // Dynamic Log Events State (Populated from Keisu's SavedVariables or Curated Defaults)
  const [chapters, setChapters] = useState(DEFAULT_CHAPTERS);
  const [dungeons, setDungeons] = useState(DEFAULT_DUNGEONS);
  const [quests, setQuests] = useState(DEFAULT_QUESTS);
  const [npcs, setNpcs] = useState(DEFAULT_NPCS);
  const [savedVarsFound, setSavedVarsFound] = useState(false);

  // Category Selection State
  const [selectedCategory, setSelectedCategory] = useState('CHAPTER');
  const [selectedItemIndex, setSelectedItemIndex] = useState(0);

  // Loading Indicator State
  const [isGenerating, setIsGenerating] = useState(false);
  const [generatingName, setGeneratingName] = useState('');
  const [loadingStep, setLoadingStep] = useState('Scraping Wowhead lore archives...');

  // 1. Fetch System Status, Initial Entries & SavedVariables Log Events on Mount
  useEffect(() => {
    fetchStatus();
    fetchInitialEntries();
    fetchLogEvents();
  }, []);

  const fetchStatus = async () => {
    try {
      const res = await fetch(`${API_BASE}/status`);
      const data = await res.json();
      setStatus(data);
    } catch (err) {
      console.error('Failed to fetch status:', err);
    }
  };

  const fetchInitialEntries = async () => {
    try {
      const res = await fetch(`${API_BASE}/entries`);
      const data = await res.json();
      setEntries(data.reverse());
    } catch (err) {
      console.error('Failed to fetch initial entries:', err);
    }
  };

  const fetchLogEvents = async () => {
    try {
      const res = await fetch(`${API_BASE}/log_events`);
      const data = await res.json();

      if (data.saved_variables_found && data.events) {
        setSavedVarsFound(true);
        if (data.events.CHAPTER && data.events.CHAPTER.length > 0) {
          setChapters(data.events.CHAPTER);
        }
        if (data.events.DUNGEON && data.events.DUNGEON.length > 0) {
          setDungeons(data.events.DUNGEON);
        }
        if (data.events.QUEST && data.events.QUEST.length > 0) {
          setQuests(data.events.QUEST);
        }
        if (data.events.NPC && data.events.NPC.length > 0) {
          setNpcs(data.events.NPC);
        }
      }
    } catch (err) {
      console.error('Failed to fetch log events from SavedVariables, using defaults:', err);
    }
  };

  // 2. Real-Time Server-Sent Events (SSE) Hook
  useEffect(() => {
    console.log('Connecting to SSE Stream:', `${API_BASE}/stream`);
    const eventSource = new EventSource(`${API_BASE}/stream`);

    eventSource.onopen = () => {
      setConnected(true);
      console.log('SSE Stream Connection Opened.');
    };

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'connection') {
          console.log('SSE Handshake:', data.message);
          return;
        }

        console.log('New SSE Entry Received:', data);
        setEntries((prevEntries) => [data, ...prevEntries]);
        setIsGenerating(false);
        setGeneratingName('');
        fetchStatus();
      } catch (err) {
        console.error('Error parsing SSE event data:', err);
      }
    };

    eventSource.onerror = (err) => {
      console.error('SSE Stream Error:', err);
      setConnected(false);
    };

    return () => {
      eventSource.close();
    };
  }, []);

  // Live feedback spinner animation state effect
  useEffect(() => {
    if (!isGenerating) return;
    const steps = [
      'Aggregating zone quest chain events...',
      'Extracting official Wowhead lore & quest objectives...',
      'Synthesizing multi-part Chapter Chronicle via AI Engine...',
      'Writing Keisu\'s Brewmaster Chapter Entry...'
    ];
    let stepIdx = 0;
    setLoadingStep(steps[0]);

    const interval = setInterval(() => {
      stepIdx = (stepIdx + 1) % steps.length;
      setLoadingStep(steps[stepIdx]);
    }, 2200);

    return () => clearInterval(interval);
  }, [isGenerating]);

  // Get active item list based on category
  const getCurrentItemList = () => {
    if (selectedCategory === 'CHAPTER') return chapters;
    if (selectedCategory === 'DUNGEON') return dungeons;
    if (selectedCategory === 'QUEST') return quests;
    return npcs;
  };

  // Trigger Simulation Handler with Loading State
  const handleGenerateClick = async () => {
    const itemList = getCurrentItemList();
    const activeItem = itemList[selectedItemIndex] || itemList[0];

    if (!activeItem) return;

    setIsGenerating(true);
    setGeneratingName(activeItem.name);

    try {
      await fetch(`${API_BASE}/simulate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          trigger_type: activeItem.type,
          entity_id: activeItem.id,
          raw_logs: activeItem.log,
        }),
      });
    } catch (err) {
      console.error('Simulation request failed:', err);
      setIsGenerating(false);
      setGeneratingName('');
    }
  };

  return (
    <div style={styles.container}>
      {/* Header Panel */}
      <header style={styles.header}>
        <div style={styles.headerTitleRow}>
          <div style={styles.portraitRing}>📜</div>
          <div>
            <h1 style={styles.headerTitle}>CAPTAIN'S LOG</h1>
            <p style={styles.headerSubtitle}>World of Warcraft Real-Time AI Chronicler</p>
          </div>
        </div>

        {/* Engine Status Badge */}
        <div style={styles.statusBadge}>
          <div style={styles.statusRow}>
            <span style={styles.statusDot(connected)}></span>
            <span style={styles.statusText}>
              {connected ? 'SSE STREAM ACTIVE' : 'RECONNECTING...'}
            </span>
          </div>

          {status && (
            <div style={styles.engineMeta}>
              <span>Engine: <strong>{status.active_engine}</strong> ({status.model_name})</span>
              <span style={{ marginLeft: '12px' }}>
                VRAM: <strong>{status.vram_gb > 0 ? `${status.vram_gb} GB` : 'CPU Mode'}</strong>
              </span>
            </div>
          )}
        </div>
      </header>

      {/* Category Dropdown Selection Panel */}
      <section style={styles.selectionPanel}>
        <div style={styles.selectionGroup}>
          <label style={styles.label}>Select Category:</label>
          <select
            style={styles.selectInput}
            value={selectedCategory}
            onChange={(e) => {
              setSelectedCategory(e.target.value);
              setSelectedItemIndex(0);
            }}
          >
            <option value="CHAPTER">📜 Quest Chapters</option>
            <option value="QUEST">⚔️ Individual Quests</option>
            <option value="DUNGEON">🏰 Dungeons & Zones</option>
            <option value="NPC">💬 NPCs & Bosses</option>
          </select>
        </div>

        <div style={styles.selectionGroupFlex}>
          <div style={styles.labelRow}>
            <label style={styles.label}>Select Target Entity:</label>
            {savedVarsFound && (
              <span style={styles.savedVarsTag}>⚡ Keisu's SavedVariables</span>
            )}
          </div>
          <select
            style={styles.selectInputFlex}
            value={selectedItemIndex}
            onChange={(e) => setSelectedItemIndex(Number(e.target.value))}
          >
            {getCurrentItemList().map((item, idx) => (
              <option key={`${item.id}-${idx}`} value={idx}>
                {item.name} {item.id && item.id !== item.name ? `(ID #${item.id})` : ''}
              </option>
            ))}
          </select>
        </div>

        <button
          style={styles.generateBtn(isGenerating)}
          disabled={isGenerating}
          onClick={handleGenerateClick}
        >
          {isGenerating ? '⏳ Chronicling...' : '⚡ Generate Journal Entry'}
        </button>
      </section>

      {/* Journal Feed Container */}
      <main style={styles.journalFeed}>
        {/* Live Loading Indicator Card */}
        {isGenerating && (
          <article style={styles.loadingCard}>
            <div style={styles.loadingHeader}>
              <span style={styles.spinnerIcon}>⌛</span>
              <span style={styles.loadingTitle}>Chronicling {generatingName}...</span>
            </div>
            <p style={styles.loadingText}>
              {loadingStep}
            </p>
            <div style={styles.progressBarBg}>
              <div style={styles.progressBarFill}></div>
            </div>
          </article>
        )}

        {entries.length === 0 && !isGenerating ? (
          <div style={styles.emptyState}>
            <p>No real-time journal entries chronicled yet.</p>
            <small>Select an entry from Keisu's real logged events above and click "Generate Journal Entry".</small>
          </div>
        ) : (
          entries.map((entry) => (
            <article key={entry.id || Math.random()} style={styles.journalCard}>
              <div style={styles.cardHeader}>
                <span style={styles.cardTimestamp}>[{entry.timestamp || 'Just now'}]</span>
                <span style={styles.cardTag}>{entry.type || entry.trigger || 'JOURNAL'}</span>
              </div>
              <div style={styles.cardContent}>
                {entry.content ? (
                  entry.content.split('\n\n').map((paragraph, idx) => (
                    <p key={idx} style={styles.paragraph}>
                      {paragraph}
                    </p>
                  ))
                ) : (
                  <p>{JSON.stringify(entry)}</p>
                )}
              </div>
            </article>
          ))
        )}
      </main>
    </div>
  );
}

// Parchment Aesthetic Styles matching WoW In-Game Interface
const styles = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
  },
  header: {
    backgroundColor: '#1c140d',
    border: '2px solid #8c6a27',
    borderRadius: '8px',
    padding: '20px 24px',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    boxShadow: '0 4px 16px rgba(0,0,0,0.6)',
  },
  headerTitleRow: {
    display: 'flex',
    alignItems: 'center',
    gap: '16px',
  },
  portraitRing: {
    fontSize: '32px',
    backgroundColor: '#2a1b0e',
    border: '2px solid #f59e0b',
    borderRadius: '50%',
    width: '54px',
    height: '54px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: {
    fontFamily: "'Cinzel', serif",
    fontSize: '26px',
    fontWeight: '900',
    color: '#f59e0b',
    letterSpacing: '1.5px',
  },
  headerSubtitle: {
    fontSize: '14px',
    color: '#94a3b8',
    marginTop: '2px',
  },
  statusBadge: {
    textAlign: 'right',
  },
  statusRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: '8px',
    marginBottom: '4px',
  },
  statusDot: (active) => ({
    width: '10px',
    height: '10px',
    borderRadius: '50%',
    backgroundColor: active ? '#22c55e' : '#ef4444',
    boxShadow: active ? '0 0 8px #22c55e' : 'none',
  }),
  statusText: {
    fontSize: '13px',
    fontWeight: '700',
    letterSpacing: '1px',
    color: '#cbd5e1',
  },
  engineMeta: {
    fontSize: '14px',
    color: '#cbd5e1',
  },
  selectionPanel: {
    backgroundColor: '#18120b',
    border: '2px solid #4a3818',
    borderRadius: '8px',
    padding: '16px 20px',
    display: 'flex',
    alignItems: 'center',
    gap: '16px',
    flexWrap: 'wrap',
  },
  selectionGroup: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
  },
  selectionGroupFlex: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
    flex: '1',
    minWidth: '240px',
  },
  labelRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: '8px',
  },
  label: {
    fontFamily: "'Cinzel', serif",
    fontSize: '12px',
    fontWeight: '700',
    color: '#f59e0b',
    letterSpacing: '0.8px',
    textTransform: 'uppercase',
  },
  savedVarsTag: {
    fontSize: '11px',
    fontWeight: '700',
    color: '#22c55e',
    backgroundColor: '#052e16',
    border: '1px solid #15803d',
    borderRadius: '4px',
    padding: '2px 6px',
  },
  selectInput: {
    backgroundColor: '#2a1b0e',
    color: '#f5eedc',
    border: '1px solid #8c6a27',
    borderRadius: '4px',
    padding: '8px 12px',
    fontFamily: "'Crimson Pro', serif",
    fontSize: '16px',
    cursor: 'pointer',
  },
  selectInputFlex: {
    backgroundColor: '#2a1b0e',
    color: '#f5eedc',
    border: '1px solid #8c6a27',
    borderRadius: '4px',
    padding: '8px 12px',
    fontFamily: "'Crimson Pro', serif",
    fontSize: '16px',
    cursor: 'pointer',
    width: '100%',
  },
  generateBtn: (disabled) => ({
    backgroundColor: disabled ? '#3a2e22' : '#f59e0b',
    color: disabled ? '#888' : '#1c140d',
    border: '1px solid #8c6a27',
    borderRadius: '6px',
    padding: '10px 20px',
    fontFamily: "'Cinzel', serif",
    fontSize: '15px',
    fontWeight: '700',
    cursor: disabled ? 'not-allowed' : 'pointer',
    boxShadow: disabled ? 'none' : '0 2px 8px rgba(245,158,11,0.4)',
    transition: 'all 0.2s ease',
    marginTop: '18px',
  }),
  journalFeed: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
  },
  loadingCard: {
    backgroundColor: '#2a1b0e',
    border: '2px dashed #f59e0b',
    borderRadius: '6px',
    padding: '20px',
    boxShadow: '0 0 16px rgba(245, 158, 11, 0.2)',
  },
  loadingHeader: {
    display: 'flex',
    alignItems: 'center',
    gap: '10px',
    marginBottom: '8px',
  },
  spinnerIcon: {
    fontSize: '22px',
  },
  loadingTitle: {
    fontFamily: "'Cinzel', serif",
    fontSize: '18px',
    fontWeight: '700',
    color: '#f59e0b',
  },
  loadingText: {
    color: '#cbd5e1',
    fontSize: '15px',
    fontStyle: 'italic',
    marginBottom: '10px',
  },
  progressBarBg: {
    height: '6px',
    backgroundColor: '#18120b',
    borderRadius: '3px',
    overflow: 'hidden',
  },
  progressBarFill: {
    height: '100%',
    backgroundColor: '#f59e0b',
    width: '100%',
    animation: 'pulse 1.2s ease-in-out infinite alternate',
  },
  journalCard: {
    backgroundColor: '#f5eedc',
    color: '#1a0e05',
    border: '3px solid #2a1b0e',
    borderRadius: '6px',
    padding: '24px',
    boxShadow: '0 6px 20px rgba(0,0,0,0.5)',
    backgroundImage: 'radial-gradient(ellipse at center, #fffdf7 0%, #f5eedc 100%)',
  },
  cardHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    borderBottom: '2px solid #8c6a27',
    paddingBottom: '8px',
    marginBottom: '16px',
  },
  cardTimestamp: {
    fontFamily: "'Cinzel', serif",
    fontSize: '15px',
    fontWeight: '700',
    color: '#1a0e05',
  },
  cardTag: {
    backgroundColor: '#2a1b0e',
    color: '#f59e0b',
    padding: '3px 10px',
    borderRadius: '4px',
    fontSize: '12px',
    fontWeight: '700',
    letterSpacing: '1px',
    textTransform: 'uppercase',
  },
  cardContent: {
    fontSize: '20px',
    lineHeight: '1.7',
  },
  paragraph: {
    marginBottom: '14px',
    textIndent: '20px',
  },
  emptyState: {
    textAlign: 'center',
    padding: '60px 20px',
    backgroundColor: '#18120b',
    border: '2px dashed #4a3818',
    borderRadius: '8px',
    color: '#94a3b8',
  },
};
