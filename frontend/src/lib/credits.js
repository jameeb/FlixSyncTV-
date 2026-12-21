// CreatorOne credit rule: 1 credit = 1 minute of FINAL exported video.
// credits = seconds / 60, rounded to the nearest hundredth (10 s = 0.17, 30 s = 0.50).
// Display/estimate only — the server charges the measured runtime after a successful export.
export function creditsForSeconds(seconds) {
  const s = Number(seconds);
  if (!Number.isFinite(s) || s <= 0) return 0;
  return Math.round((s * 100) / 60 + 1e-9) / 100;
}

export function formatCredits(credits) {
  const n = Number(credits);
  return (Number.isFinite(n) ? n : 0).toFixed(2);
}
