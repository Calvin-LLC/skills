export function formatKr(amount) {
  const whole = Math.floor(amount);
  const ore = Math.round((amount - whole) * 100);
  return ore === 0 ? `${whole} kr` : `${whole},${String(ore).padStart(2, "0")} kr`;
}

export function csvRow(cells) {
  return cells.map((cell) => `"${cell}"`).join(";");
}
