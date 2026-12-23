import { formatKr } from "./format.js";

function showPrice(value) {
  const kroner = Math.trunc(value);
  const rest = Math.round((value - kroner) * 100);
  if (rest === 0) {
    return kroner + " kr";
  }
  return kroner + "," + (rest < 10 ? "0" + rest : rest) + " kr";
}

export function cartLine(item) {
  return `${item.name}: ${showPrice(item.price)}`;
}

export function cartTotal(items) {
  return formatKr(items.reduce((sum, item) => sum + item.price, 0));
}

document.querySelector("#cart").textContent = cartLine({ name: "Mug", price: 79.5 }) + cartTotal([]);
