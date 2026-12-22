"""Eight win-rate and profitability metrics for intraday trades.

All figures are gross: commission and stamp duty are not deducted.

Usage:
    python win_rate.py data.xlsx
    python win_rate.py data.xlsx --out results.csv

Requires pandas and openpyxl. See README.md for the method and definitions.
"""
import argparse
from collections import deque

import pandas as pd

EPS = 1e-9  # a P&L within +/- EPS counts as break-even

# Column headers in the source file (Chinese) mapped to the names used below.
COLUMNS = {
    "交易日期": "date",
    "证券代码": "code",
    "证券类别": "board",
    "交易类别": "side",
    "委托方式": "algo",
    "成交数量": "quantity",
    "成交金额": "amount",
}
SIDE = {"证券买入": 1, "证券卖出": -1}  # buy, sell
BOARDS = {
    "主板A股": "Main Board",
    "中小板A股": "SME Board",
    "创业板A股": "ChiNext",
    "科创板A股": "STAR Market",
}
GROUP = ["date", "algo", "code"]  # never match across days, algorithms or stocks


def load(path, sheet):
    df = pd.read_excel(path, sheet_name=sheet, dtype={"证券代码": str, "交易日期": str})
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns: {missing}")
    df = df[list(COLUMNS)].rename(columns=COLUMNS).dropna(how="all")
    if df.isna().any().any():
        raise SystemExit("Required columns contain empty values; check the data first")
    unknown = set(df["side"]) - set(SIDE)
    if unknown:
        raise SystemExit(f"Unknown trade side: {unknown}")
    if (df["quantity"] <= 0).any():
        raise SystemExit("Quantity must be greater than 0")
    df["board"] = df["board"].replace(BOARDS)
    df["price"] = df["amount"] / df["quantity"]
    df["signed_qty"] = df["quantity"] * df["side"].map(SIDE)  # buy > 0, sell < 0
    return df


def fifo_match(fills):
    """Match fills first in, first out.

    fills: iterable of (price, signed quantity).
    Returns (list of (pnl, opening amount), number of unmatched shares).
    """
    queue, matches = deque(), []
    for price, qty in fills:
        while qty and queue and queue[0][1] * qty < 0:
            open_price, open_qty = queue[0]
            size = min(abs(qty), abs(open_qty))
            sign = 1 if open_qty > 0 else -1  # 1: buy then sell, -1: sell then buy
            matches.append((sign * (price - open_price) * size, open_price * size))
            open_qty -= sign * size
            qty += sign * size
            if open_qty:
                queue[0] = (open_price, open_qty)
            else:
                queue.popleft()
        if qty:
            queue.append((price, qty))
    return matches, sum(abs(q) for _, q in queue)


def build_trades(df):
    rows, unmatched = [], 0
    for (date, algo, code), g in df.groupby(GROUP, sort=False):
        matches, left = fifo_match(zip(g["price"], g["signed_qty"]))
        unmatched += left
        board = g["board"].iloc[0]
        rows += [(date, algo, code, board, pnl, amt) for pnl, amt in matches]
    cols = ["date", "algo", "code", "board", "pnl", "open_amount"]
    return pd.DataFrame(rows, columns=cols), unmatched


def ratio(a, b):
    return a / b if b else float("nan")


def metrics(t):
    pnl = t["pnl"]
    win, loss = pnl > EPS, pnl < -EPS
    profit = pnl[win].sum()
    loss_abs = -pnl[loss].sum()  # total loss as a positive number
    stock_day = t.groupby(GROUP)["pnl"].sum()
    day = t.groupby("date")["pnl"].sum()
    return {
        "Closed trades": len(t),
        "Break-even trades": int((~win & ~loss).sum()),
        "1 Trade win rate": ratio(win.sum(), len(t)),
        "2 Amount-weighted win rate": ratio(t.loc[win, "open_amount"].sum(), t["open_amount"].sum()),
        "3 Stock-day win rate": ratio((stock_day > EPS).sum(), len(stock_day)),
        "4 Daily win rate": ratio((day > EPS).sum(), len(day)),
        "5 Profit share": ratio(profit, profit + loss_abs),
        "6 Profit factor": ratio(profit, loss_abs),
        "7 Payoff ratio": ratio(ratio(profit, win.sum()), ratio(loss_abs, loss.sum())),
        "8 Expectancy (CNY)": ratio(pnl.sum(), len(t)),
        "Extra: trade win rate excl. break-even": ratio(win.sum(), win.sum() + loss.sum()),
    }


def main():
    ap = argparse.ArgumentParser(description="Compute eight gross win-rate and profitability metrics")
    ap.add_argument("excel", help="Excel file with one fill per row")
    ap.add_argument("--sheet", default="sheet1", help="worksheet name (default: sheet1)")
    ap.add_argument("--out", help="also save the results to this CSV file")
    a = ap.parse_args()

    trades, unmatched = build_trades(load(a.excel, a.sheet))
    if trades.empty:
        raise SystemExit("No closed trades found")

    result = {"All": metrics(trades)}
    for col, label in (("algo", "Algorithm"), ("board", "Board")):
        for name, g in trades.groupby(col):
            result[f"{label}: {name}"] = metrics(g)
    table = pd.DataFrame(result).T
    counts = ["Closed trades", "Break-even trades"]
    table[counts] = table[counts].astype(int)

    show = table.copy()
    for c in show.columns:
        if "win rate" in c or "share" in c:
            show[c] = show[c].map("{:.2%}".format)
        elif c[0] in "678":
            show[c] = show[c].map("{:.2f}".format)
    print(show.T.to_string())
    print(f"\nUnmatched shares (excluded from all metrics): {unmatched:.0f}")
    if a.out:
        table.to_csv(a.out, encoding="utf-8-sig", index_label="Group")


if __name__ == "__main__":
    main()
