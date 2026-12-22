# Eight Win-Rate Metrics for Intraday Trades

## Background

This project comes from my 2024 internship at China Galaxy Securities. One of my tasks was to calculate the win rate of trading algorithms, overall and across market boards. This repository reworks my original script and extends it from one win rate to eight metrics. The work used anonymised data.

## Purpose

The metrics measure how good an algorithm's trading decisions are. All figures are therefore **gross**: commission and stamp duty are not deducted.

## Usage

```bash
pip install pandas openpyxl
python win_rate.py data.xlsx --out results.csv
```

The script reports all eight metrics overall, by algorithm and by board.

## Data

Neither the data nor any results calculated from it are included. To run the script, prepare an Excel file with one fill (executed order) per row. The script reads the worksheet `sheet1` by default; use `--sheet` to change it.

The source file has Chinese column headers, and the script expects them exactly as shown.

### Columns the script needs

| Column | Meaning | Format |
|---|---|---|
| `交易日期` | Trade date | Text, YYYYMMDD, no time of day |
| `证券代码` | Stock code | Text, 6 digits, leading zeros kept |
| `证券类别` | Market board | `主板A股` (Main Board), `中小板A股` (SME Board), `创业板A股` (ChiNext), `科创板A股` (STAR Market) |
| `交易类别` | Trade side | `证券买入` (buy) or `证券卖出` (sell) |
| `委托方式` | Algorithm that placed the order | Text |
| `成交数量` | Shares traded | Positive number |
| `成交金额` | Amount traded, in CNY | Positive number. Price = amount / shares |

### Other columns in the original dataset (not used)

| Column | Meaning |
|---|---|
| `客户号`, `客户姓名` | Client ID and name, anonymised |
| `证券市场` | Exchange: Shanghai or Shenzhen A-shares |
| `证券名称` | Stock name |
| `服务人` | Service staff member, anonymised |
| `佣金`, `印花税` | Commission and stamp duty, derived from the amount |
| `板块`, `type`, `class`, `Method`, `Q`, `M`, `SN` | Codes and signed quantities or amounts derived from other columns |

## Step 1: Match fills into closed trades

All eight metrics use the same set of matched trades.

1. **Group** fills by date, algorithm and stock. Nothing is matched across days, algorithms or stocks.
2. **Match** first in, first out (FIFO). Each fill is matched with the earliest open fill on the opposite side. If the sizes differ, the fill is split and the rest continues to match.
3. **Calculate P&L** as (sell price - buy price) × matched shares. This covers both buy-then-sell and sell-then-buy.
4. **Leave out open positions.** Shares with no opposite fill on the same day are excluded from every metric.

Example: buy 100 shares at 10, buy 100 at 11, then sell 150 at 12.

| Match | Shares | P&L (CNY) |
|---|---|---|
| Bought at 10, sold at 12 | 100 | +200 |
| Bought at 11, sold at 12 | 50 | +50 |
| Remaining shares | 50 | Open, excluded |

## Step 2: Calculate the metrics

**Total loss is always a positive number.** Break-even trades do not count as wins, but they do count towards the total number of trades.

### How often the algorithm wins

| Metric | Definition | Notes |
|---|---|---|
| 1. Trade win rate | Winning trades / all closed trades | Every match counts once, so an order filled in several parts counts several times |
| 2. Amount-weighted win rate | Opening amount of winning trades / opening amount of all closed trades | Larger trades carry more weight |
| 3. Stock-day win rate | Winning stock-days / all stock-days | A stock-day is one stock traded by one algorithm on one day. P&L is summed first, so split orders have little effect |
| 4. Daily win rate | Winning days / all days | P&L is summed over the whole day first |

### How much the algorithm wins

| Metric | Definition | Notes |
|---|---|---|
| 5. Profit share | Total profit / (total profit + total loss) | 50% means break-even |
| 6. Profit factor | Total profit / total loss | 1 means break-even |
| 7. Payoff ratio | Average win / average loss | Only meaningful together with the win rate |
| 8. Expectancy | Net P&L / all closed trades | Average CNY per closed trade; depends on trade size |

How they relate:

- Profit share = profit factor / (1 + profit factor), so the two carry the same information.
- Profit factor = payoff ratio × winning trades / losing trades.
- Ignoring break-even trades, the win rate needed to break even is 1 / (1 + payoff ratio).

## Which metrics to use

**Stock-day win rate and profit factor** work well as a pair. The first shows how often the algorithm wins and is barely affected by split orders. The second shows whether its wins outweigh its losses.

Metrics 1, 3 and 4 should not be compared with each other. Summing P&L over a larger unit lets wins offset losses, which changes the win rate.

## Limitations

- The data has dates but no times, so FIFO follows the row order of the file, and that order affects the matching.
- Only trades closed on the same day are measured.
- Gross figures are not actual returns.
- There is no comparison with the market or with random trading, so these metrics alone cannot show that an algorithm has predictive skill.
