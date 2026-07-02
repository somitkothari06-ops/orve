import { useEffect, useState, useRef } from "react";
import { FileText, Folders, Layers, RefreshCw, Zap } from "lucide-react";
import { vedaGetRanking, vedaTriggerBatchAnalysis, vedaBatchStatus } from "../api";
import { motion, AnimatePresence } from "./motion";
import AddToUniverse from "./veda/AddToUniverse";
import RankingTable from "./veda/RankingTable";
import SectorView from "./veda/SectorView";
import CatalystLog from "./veda/CatalystLog";
import Reports from "./veda/Reports";
import AlertPanel from "./veda/AlertPanel";
import ValuationBands from "./veda/ValuationBands";

const USER_ID_KEY = "orve_user_id";
function getUserId() {
  let id = localStorage.getItem(USER_ID_KEY);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(USER_ID_KEY, id);
  }
  return id;
}

const TABS = [
  { key: "ranking", label: "Ranking", icon: Layers },
  { key: "sectors", label: "Sector View", icon: Folders },
  { key: "catalysts", label: "Catalysts", icon: Zap },
  { key: "reports", label: "Reports", icon: FileText },
];

function classNames(...args) {
  return args.filter(Boolean).join(" ");
}

export default function VEDA({ onSelectTicker }) {
  const [userId] = useState(getUserId);
  const [activeTab, setActiveTab] = useState("ranking");
  const [runId, setRunId] = useState(null);
  const [selectedForBands, setSelectedForBands] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [loadingRunId, setLoadingRunId] = useState(true);
  const [sectorFilter, setSectorFilter] = useState("");
  const [batchRefreshing, setBatchRefreshing] = useState(false);
  const autoTriggered = useRef(false);

  useEffect(() => {
    (async () => {
      setLoadingRunId(true);
      try {
        const data = await vedaGetRanking(null, "upside_pct", "desc", null, undefined);
        if (data.run_id) {
          setRunId(data.run_id);
          // Auto-trigger if stale
          if (!autoTriggered.current) {
            autoTriggered.current = true;
            const m = data.run_id.match(/run_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/);
            if (m) {
              const then = new Date(+m[1], +m[2]-1, +m[3], +m[4], +m[5], +m[6]);
              const hours = (Date.now() - then.getTime()) / 3600000;
              if (hours > 12) triggerBackgroundBatch();
            } else {
              triggerBackgroundBatch();
            }
          }
        } else {
          // No ranking data at all — trigger batch
          autoTriggered.current = true;
          triggerBackgroundBatch();
        }
      } catch {
        autoTriggered.current = true;
        triggerBackgroundBatch();
      }
      setLoadingRunId(false);
    })();
  }, []);

  async function triggerBackgroundBatch() {
    setBatchRefreshing(true);
    try {
      const { run_id } = await vedaTriggerBatchAnalysis(userId);
      setRunId(run_id);
      let attempts = 0;
      const MAX_ATTEMPTS = 60; // give up after ~2 min
      function scheduleNextPoll(delay) {
        if (attempts >= MAX_ATTEMPTS) {
          setBatchRefreshing(false);
          return;
        }
        setTimeout(async () => {
          attempts++;
          try {
            const status = await vedaBatchStatus(run_id);
            if (status.status === "done") {
              setBatchRefreshing(false);
              setRefreshKey((k) => k + 1);
            } else {
              // Exponential backoff: 2s → 4s → 8s → capped at 15s
              scheduleNextPoll(Math.min(2000 * Math.pow(1.5, Math.floor(attempts / 5)), 15000));
            }
          } catch {
            setBatchRefreshing(false);
          }
        }, delay);
      }
      scheduleNextPoll(2000);
    } catch {
      setBatchRefreshing(false);
    }
  }

  function handleSelectTicker(ticker) {
    setSelectedForBands(ticker);
    onSelectTicker?.(ticker);
  }

  function handleUniverseAdded() {
    setRefreshKey((k) => k + 1);
  }

  function handleSelectSector(sector) {
    setSectorFilter(sector || "");
    setActiveTab("ranking");
  }

  return (
    <div className="veda-dashboard">
      <div className="veda-nav">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            className={classNames("veda-nav-btn", activeTab === tab.key && "active")}
            onClick={() => setActiveTab(tab.key)}
          >
            <tab.icon size={16} />
            <span>{tab.label}</span>
          </button>
        ))}
        {batchRefreshing && (
          <span style={{
            marginLeft: "auto", fontSize: 10, color: "var(--warn)",
            display: "flex", alignItems: "center", gap: 4, padding: "4px 8px",
            background: "rgba(229,192,123,0.1)", borderRadius: 12,
          }}>
            <RefreshCw size={10} style={{ animation: "spin 1s linear infinite" }} />
            Refreshing analysis…
          </span>
        )}
      </div>
      <AnimatePresence mode="wait">
        <motion.div
          key={activeTab}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.15, ease: [0.22, 1, 0.36, 1] }}
        >
          {activeTab === "ranking" && (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16 }}>
                <AddToUniverse userId={userId} onAdded={handleUniverseAdded} />
              </div>
              <AlertPanel onSelectTicker={handleSelectTicker} />
              <RankingTable key={refreshKey} userId={userId} runId={runId} onSelectTicker={handleSelectTicker} sectorFilter={sectorFilter} />
              <ValuationBands ticker={selectedForBands} onClose={() => setSelectedForBands(null)} />
            </>
          )}
          {activeTab === "sectors" && <SectorView runId={runId} onSelectSector={handleSelectSector} />}
          {activeTab === "catalysts" && <CatalystLog />}
          {activeTab === "reports" && <Reports />}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
