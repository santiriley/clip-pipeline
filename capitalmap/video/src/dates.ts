const MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

/** One date everywhere: "DEC 10, 2026". Accepts "Dec 10, 2026", "10 DEC 2026", and an ISO day. */
export function displayDate(s?: string): string {
  if (!s) return "";
  const iso = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (iso) {
    const month = MONTHS[Number(iso[2]) - 1];
    return month ? `${month} ${Number(iso[3])}, ${iso[1]}` : s.toUpperCase();
  }
  const monthFirst = s.match(/([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})/);
  if (monthFirst) return `${monthFirst[1].slice(0, 3).toUpperCase()} ${Number(monthFirst[2])}, ${monthFirst[3]}`;
  const dayFirst = s.match(/(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})/);
  if (dayFirst) return `${dayFirst[2].slice(0, 3).toUpperCase()} ${Number(dayFirst[1])}, ${dayFirst[3]}`;
  return s.toUpperCase();
}
