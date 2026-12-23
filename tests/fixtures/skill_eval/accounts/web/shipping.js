export function pickShipping(cart, customer) {
  if (cart.items.length > 0) {
    if (customer.country === "NO") {
      if (cart.total >= 500) {
        return "free";
      } else {
        if (cart.weight > 10) {
          if (customer.company) {
            return "pallet";
          } else {
            return "pickup";
          }
        } else {
          return "post";
        }
      }
    } else if (customer.country === "SE" || customer.country === "DK") {
      if (cart.weight > 20) {
        return "pallet";
      } else if (cart.total >= 1000) {
        return "free";
      }
      return "nordic";
    }
    return "world";
  }
  return "none";
}

document.querySelector("#shipping").textContent = pickShipping({ items: [1], total: 80, weight: 1 }, { country: "NO" });
