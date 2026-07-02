import { useEffect, useState, useRef } from "react";
import { Search } from "lucide-react";
import { vedaAddToUniverse, searchTickers } from "../../api";
import { motion } from "../motion";

export default function AddToUniverse({ userId, onAdded }) {
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [highlighted, setHighlighted] = useState(0);
  const [loading, setLoading] = useState(false);
  const [adding, setAdding] = useState(false);
  const debounceRef = useRef(null);
  const boxRef = useRef(null);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (query.trim().length < 2) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    debounceRef.current = setTimeout(async () => {
      setLoading(true);
      try {
        const results = await searchTickers(query.trim());
        setSuggestions(results);
        setOpen(results.length > 0);
        setHighlighted(0);
      } catch {
        setSuggestions([]);
        setOpen(false);
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => clearTimeout(debounceRef.current);
  }, [query]);

  useEffect(() => {
    function onClickOutside(e) {
      if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  async function add(ticker, name) {
    setAdding(true);
    try {
      await vedaAddToUniverse(ticker, name, null, null, userId);
    } catch { /* best-effort */ }
    setQuery("");
    setSuggestions([]);
    setOpen(false);
    setAdding(false);
    onAdded?.();
  }

  function pick(ticker) {
    add(ticker, ticker);
  }

  function onKeyDown(e) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setHighlighted((h) => (h + 1) % suggestions.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setHighlighted((h) => (h - 1 + suggestions.length) % suggestions.length); }
    else if (e.key === "Enter") { e.preventDefault(); add(suggestions[highlighted].symbol, suggestions[highlighted].name); }
    else if (e.key === "Escape") { setOpen(false); }
  }

  return (
    <div ref={boxRef} style={{ position: "relative", zIndex: 9999 }}>
      <form
        className="veda-add-stock"
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim()) pick(query.trim().toUpperCase());
        }}
      >
        <Search size={14} />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={onKeyDown}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          placeholder="Add stock to universe…"
          aria-label="Add stock to VEDA universe"
          aria-autocomplete="list"
          aria-expanded={open}
          spellCheck={false}
          autoComplete="off"
          autoCorrect="off"
        />
        <span className="kbd">{adding ? "…" : loading ? "Searching…" : "Add"}</span>
      </form>
      {open && (
        <motion.ul
          role="listbox"
          className="veda-suggestions"
          initial={{ opacity: 0, y: -8, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.15, ease: [0.22, 1, 0.36, 1] }}
        >
          {suggestions.map((s, i) => (
            <li
              key={s.symbol}
              role="option"
              aria-selected={i === highlighted}
              onMouseEnter={() => setHighlighted(i)}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => { add(s.symbol, s.name); }}
              style={{
                background: i === highlighted ? "var(--panel-hover)" : "transparent",
              }}
            >
              <span>{s.name}</span>
              <span className="mono">{s.symbol}</span>
            </li>
          ))}
        </motion.ul>
      )}
    </div>
  );
}
