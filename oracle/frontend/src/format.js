export function fmtNum(n, decimals = 2) {
    if (n === null || n === undefined || Number.isNaN(n))
        return "—";
    return n.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
export function fmtPct(n, decimals = 1) {
    if (n === null || n === undefined || Number.isNaN(n))
        return "—";
    return `${n.toFixed(decimals)}%`;
}
/** Compact large-money formatter. INR is shown in crore (the convention
 * Indian users read); other currencies fall back to millions/billions. */
export function fmtCrore(n, currency = "INR") {
    if (n === null || n === undefined || Number.isNaN(n))
        return "—";
    if (currency === "INR") {
        return `₹${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr`;
    }
    if (Math.abs(n) >= 1e9)
        return `${(n / 1e9).toFixed(2)}B`;
    return `${(n / 1e6).toFixed(1)}M`;
}
/** Human-readable large money for prose: INR in lakh-crore / crore, other
 * currencies in billions/millions. Avoids the unreadable raw "42,22,62,70,86,336". */
export function fmtBigMoney(n, currency = "INR") {
    if (n === null || n === undefined || Number.isNaN(n))
        return "—";
    if (currency === "INR") {
        const crore = n / 1e7;
        if (crore >= 1e5)
            return `₹${(crore / 1e5).toFixed(2)} lakh crore`;
        return `₹${crore.toLocaleString("en-IN", { maximumFractionDigits: 0 })} crore`;
    }
    if (Math.abs(n) >= 1e9)
        return `${currency} ${(n / 1e9).toFixed(2)}B`;
    return `${currency} ${(n / 1e6).toFixed(1)}M`;
}
export function statusColor(status) {
    if (status === "green")
        return "var(--green)";
    if (status === "red")
        return "var(--red)";
    return "var(--neutral)";
}
