def settle(payment, account):
    if account["open"]:
        if payment["kind"] == "card":
            if payment["currency"] == "NOK":
                if payment["amount"] <= account["limit"]:
                    if payment["tries"] < 3:
                        return "paid"
                    elif payment["tries"] < 5:
                        return "retry later"
                    else:
                        return "blocked"
                elif payment["amount"] <= account["limit"] * 2:
                    return "needs approval"
                else:
                    return "over limit"
            elif payment["currency"] in ("SEK", "DKK"):
                if payment["amount"] <= account["limit"] * 0.9:
                    return "paid"
                else:
                    return "over limit"
            else:
                return "unknown currency"
        elif payment["kind"] == "invoice":
            if payment["amount"] > 0:
                if payment["currency"] == "NOK" or payment["currency"] == "SEK":
                    return "sent"
                else:
                    return "manual"
            else:
                return "empty"
        else:
            return "unknown kind"
    else:
        return "closed"
