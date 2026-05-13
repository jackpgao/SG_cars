from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path


DATA_PATH = Path("data/latest.json")


def brand_of(row: dict) -> str:
    text = f"{row.get('watchlist', '')} {row.get('model', '')}".upper()
    if "MINI" in text:
        return "MINI"
    if "BMW" in text:
        return "BMW"
    return "Other"


def model_family(row: dict) -> str:
    model = row.get("model", "")
    upper = model.upper()
    if "MINI" in upper:
        if "JOHN COOPER" in upper or "JCW" in upper:
            return "MINI JCW"
        return "MINI Cooper S"
    match = re.search(r"\b(M?\d{3}I?)\b", upper)
    if match:
        return match.group(1).replace("I", "i")
    if "4 SERIES" in upper:
        return "BMW 4 Series"
    if "3 SERIES" in upper:
        return "BMW 3 Series"
    return "Other"


def clean_rows(rows: list[dict]) -> list[dict]:
    seen = set()
    cleaned = []
    for row in rows:
        link = row.get("link")
        if not link or link in seen:
            continue
        seen.add(link)
        required = ["price_sgd", "registration_year", "mileage_km", "coe_months", "engine_cc"]
        if any(row.get(key) in (None, "") for key in required):
            continue
        price = float(row["price_sgd"])
        coe_years = float(row["coe_months"]) / 12.0
        if price <= 0 or coe_years <= 0:
            continue
        item = dict(row)
        item["brand"] = brand_of(row)
        item["family"] = model_family(row)
        item["coe_years"] = coe_years
        item["mileage_10k"] = float(row["mileage_km"]) / 10000.0
        item["engine_100cc"] = float(row["engine_cc"]) / 100.0
        item["price_sgd"] = price
        item["annualized_price_sgd"] = row.get("annualized_price_sgd") or price / coe_years
        cleaned.append(item)
    return cleaned


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        return float("nan")
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 3 or len(xs) != len(ys):
        return float("nan")
    mx = mean(xs)
    my = mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return cov / (sx * sy)


def solve_linear(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    matrix = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda idx: abs(matrix[idx][col]))
        if abs(matrix[pivot][col]) < 1e-10:
            raise ValueError("Singular matrix")
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        pivot_value = matrix[col][col]
        for j in range(col, n + 1):
            matrix[col][j] /= pivot_value
        for i in range(n):
            if i == col:
                continue
            factor = matrix[i][col]
            for j in range(col, n + 1):
                matrix[i][j] -= factor * matrix[col][j]
    return [matrix[i][n] for i in range(n)]


def ols(rows: list[dict], target_key: str, features: list[tuple[str, str]]) -> dict:
    x_rows = []
    y_values = []
    for row in rows:
        values = [feature(row) for _, feature in features]
        if any(value is None or math.isnan(float(value)) for value in values):
            continue
        x_rows.append([1.0] + [float(value) for value in values])
        y_values.append(float(row[target_key]))

    p = len(features) + 1
    xtx = [[0.0 for _ in range(p)] for _ in range(p)]
    xty = [0.0 for _ in range(p)]
    for row, y in zip(x_rows, y_values):
        for i in range(p):
            xty[i] += row[i] * y
            for j in range(p):
                xtx[i][j] += row[i] * row[j]

    beta = solve_linear(xtx, xty)
    predictions = [sum(coef * value for coef, value in zip(beta, row)) for row in x_rows]
    y_mean = mean(y_values)
    sse = sum((y - pred) ** 2 for y, pred in zip(y_values, predictions))
    sst = sum((y - y_mean) ** 2 for y in y_values)
    r2 = 1 - sse / sst if sst else float("nan")

    feature_rows = []
    for idx, (name, _) in enumerate(features, start=1):
        values = [row[idx] for row in x_rows]
        sd_x = math.sqrt(sum((value - mean(values)) ** 2 for value in values) / len(values))
        sd_y = math.sqrt(sum((value - y_mean) ** 2 for value in y_values) / len(y_values))
        standardized = beta[idx] * sd_x / sd_y if sd_y else float("nan")
        feature_rows.append(
            {
                "feature": name,
                "coef": beta[idx],
                "standardized_beta": standardized,
            }
        )

    residuals = []
    for row, predicted in zip(rows, predictions):
        residuals.append((row["price_sgd"] - predicted, predicted, row))
    residuals.sort(key=lambda item: item[0])

    return {
        "n": len(y_values),
        "r2": r2,
        "intercept": beta[0],
        "features": sorted(feature_rows, key=lambda item: abs(item["standardized_beta"]), reverse=True),
        "most_below_model": residuals[:5],
        "most_above_model": residuals[-5:][::-1],
    }


def grouped(rows: list[dict], key: str) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    summary = []
    for name, items in groups.items():
        summary.append(
            {
                "name": name,
                "count": len(items),
                "avg_price": mean([row["price_sgd"] for row in items]),
                "median_price": median([row["price_sgd"] for row in items]),
                "avg_annual": mean([row["annualized_price_sgd"] for row in items]),
                "avg_coe": mean([row["coe_years"] for row in items]),
                "avg_mileage": mean([row["mileage_km"] for row in items]),
                "avg_engine": mean([row["engine_cc"] for row in items]),
            }
        )
    return sorted(summary, key=lambda item: item["avg_price"], reverse=True)


def fmt_money(value: float) -> str:
    return f"S${round(value):,}"


def fmt_num(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}"


def print_group_table(title: str, rows: list[dict]) -> None:
    print(f"\n{title}")
    print("name,count,avg_price,median_price,avg_annual,avg_coe_years,avg_mileage,avg_engine_cc")
    for row in rows:
        print(
            ",".join(
                [
                    str(row["name"]),
                    str(row["count"]),
                    fmt_money(row["avg_price"]),
                    fmt_money(row["median_price"]),
                    fmt_money(row["avg_annual"]),
                    fmt_num(row["avg_coe"], 1),
                    f"{round(row['avg_mileage']):,}",
                    f"{round(row['avg_engine']):,}",
                ]
            )
        )


def main() -> None:
    payload = json.loads(DATA_PATH.read_text())
    rows = clean_rows(payload["shortlist"])
    print(f"Dataset: {len(rows)} complete unique shortlist cars from {payload['generated_at']}")

    targets = {
        "total_price": [row["price_sgd"] for row in rows],
        "annualized_price": [row["annualized_price_sgd"] for row in rows],
    }
    factors = {
        "coe_years": [row["coe_years"] for row in rows],
        "registration_year": [row["registration_year"] for row in rows],
        "mileage_km": [row["mileage_km"] for row in rows],
        "engine_cc": [row["engine_cc"] for row in rows],
        "bmw_dummy": [1 if row["brand"] == "BMW" else 0 for row in rows],
    }

    print("\nPearson correlations")
    print("factor,total_price,annualized_price")
    for name, values in factors.items():
        print(
            f"{name},{fmt_num(pearson(values, targets['total_price']), 3)},"
            f"{fmt_num(pearson(values, targets['annualized_price']), 3)}"
        )

    features = [
        ("COE years", lambda row: row["coe_years"]),
        ("Mileage / 10k km", lambda row: row["mileage_10k"]),
        ("Engine / 100cc", lambda row: row["engine_100cc"]),
        ("BMW vs MINI", lambda row: 1 if row["brand"] == "BMW" else 0),
    ]
    total_model = ols(rows, "price_sgd", features)
    annual_model = ols(rows, "annualized_price_sgd", features)

    print("\nOLS model for total listed price")
    print(f"n={total_model['n']} r2={fmt_num(total_model['r2'], 3)}")
    print("feature,coefficient_sgd,standardized_beta")
    for item in total_model["features"]:
        print(f"{item['feature']},{fmt_money(item['coef'])},{fmt_num(item['standardized_beta'], 3)}")

    print("\nOLS model for annualized price")
    print(f"n={annual_model['n']} r2={fmt_num(annual_model['r2'], 3)}")
    print("feature,coefficient_sgd_per_year,standardized_beta")
    for item in annual_model["features"]:
        print(f"{item['feature']},{fmt_money(item['coef'])},{fmt_num(item['standardized_beta'], 3)}")

    print_group_table("By brand", grouped(rows, "brand"))
    print_group_table("By model family", grouped(rows, "family")[:12])

    print("\nLargest negative residuals vs total-price model")
    print("diff,predicted,model,price,coe_years,mileage,engine_cc,link")
    for diff, predicted, row in total_model["most_below_model"]:
        print(
            ",".join(
                [
                    fmt_money(diff),
                    fmt_money(predicted),
                    row["model"].replace(",", " "),
                    fmt_money(row["price_sgd"]),
                    fmt_num(row["coe_years"], 1),
                    f"{round(row['mileage_km']):,}",
                    f"{round(row['engine_cc']):,}",
                    row["link"],
                ]
            )
        )

    print("\nLargest positive residuals vs total-price model")
    print("diff,predicted,model,price,coe_years,mileage,engine_cc,link")
    for diff, predicted, row in total_model["most_above_model"]:
        print(
            ",".join(
                [
                    fmt_money(diff),
                    fmt_money(predicted),
                    row["model"].replace(",", " "),
                    fmt_money(row["price_sgd"]),
                    fmt_num(row["coe_years"], 1),
                    f"{round(row['mileage_km']):,}",
                    f"{round(row['engine_cc']):,}",
                    row["link"],
                ]
            )
        )


if __name__ == "__main__":
    main()
