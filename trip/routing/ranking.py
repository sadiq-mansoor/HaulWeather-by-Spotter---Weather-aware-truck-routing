"""Nearest-checkpoint mileage and lexicographic route comparison."""


def summarize(points):
    miles = [0.0] * 5
    unknown = 0.0
    for left, right in zip(points, points[1:]):
        half = (right["mile"] - left["mile"]) / 2
        for risk in (left["risk"], right["risk"]):
            if risk is None:
                unknown += half
            else:
                miles[risk] += half
    total = sum(miles)
    return {
        "riskMiles": miles,
        "unknownMiles": unknown,
        "averageRisk": sum(i * d for i, d in enumerate(miles)) / total
        if total and not unknown
        else None,
        "worst": max((p["risk"] for p in points if p["risk"] is not None), default=None),
    }


def rank(route):
    s = route["summary"]
    return (
        round(s["riskMiles"][3], 9),
        round(s["riskMiles"][2], 9),
        round(s["averageRisk"], 1),
        route["seconds"],
    )


def eligible(route):
    s = route["summary"]
    return (
        s["averageRisk"] is not None
        and s["unknownMiles"] == 0
        and s["worst"] in range(4)
        and not s["riskMiles"][4]
    )


def recommend(routes):
    winner = min((r for r in routes if eligible(r)), key=rank, default=None)
    return winner["id"] if winner else None


def explain(routes):
    eligible_routes = sorted((r for r in routes if eligible(r)), key=rank)
    winner = eligible_routes[0] if eligible_routes else None
    complete = [r for r in routes if r["summary"]["averageRisk"] is not None]
    least_bad = min(complete, key=lambda r: (r["summary"]["riskMiles"][4], rank(r)), default=None)
    for r in routes:
        s = r["summary"]
        s["rankedAverage"] = round(s["averageRisk"], 1) if s["averageRisk"] is not None else None
        if s["unknownMiles"]:
            why = f"{s['unknownMiles']:.1f} miles have unknown weather."
        elif s["riskMiles"][4]:
            why = f"{s['riskMiles'][4]:.1f} No Travel miles exclude this route."
        elif len(eligible_routes) == 1:
            why = "Only route with complete coverage and zero No Travel miles."
        else:
            other = eligible_routes[1] if r is winner else winner
            why = f"Tied on all four criteria with Route {other['id']}."
            for a, b, label in zip(
                rank(r),
                rank(other),
                ("Severe miles", "High miles", "average risk", "drive time (minutes)"),
            ):
                if a != b:
                    delta = abs(a - b) / (60 if label.startswith("drive") else 1)
                    why = f"{label.capitalize()}: {delta:.1f} {'less' if a < b else 'more'} than Route {other['id']}."
                    break
        r["reason"] = why
    return (winner["id"] if winner else None, least_bad["id"] if least_bad and not winner else None)
