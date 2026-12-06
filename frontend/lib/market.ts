/** NSE cash-market session, computed in IST. Exchange holidays are not known here, so the label says so. */
export type MarketPhase = "pre_open" | "open" | "closed";

export function marketStatus(now = new Date()): { phase: MarketPhase; label: string; detail: string } {
  const ist = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
  const day = ist.getDay();
  const mins = ist.getHours() * 60 + ist.getMinutes();
  const weekday = day >= 1 && day <= 5;
  const time = ist.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  if (weekday && mins >= 9 * 60 && mins < 9 * 60 + 15) return { phase: "pre_open", label: "Pre-open", detail: `${time} IST · regular session 09:15–15:30` };
  if (weekday && mins >= 9 * 60 + 15 && mins < 15 * 60 + 30) return { phase: "open", label: "Market open", detail: `${time} IST · closes 15:30 (exchange holidays not checked)` };
  return { phase: "closed", label: "Market closed", detail: `${time} IST · regular session Mon–Fri 09:15–15:30` };
}
