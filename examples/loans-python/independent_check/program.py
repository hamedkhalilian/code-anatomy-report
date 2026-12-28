import csv
import sys

FEE = 0.01


def main():
    path = sys.argv[1]
    i = float(sys.argv[2])
    with open(path, newline="", encoding="utf-8") as f:
        loans = [(r["id"], float(r["principal"]), float(r["rate"]), int(r["years"]))
                 for r in csv.DictReader(f)]
    loans.sort()
    total = 0.0
    for name, p, c, n in loans:
        if n <= 0:
            print(f"error: loan {name}: years must be positive", file=sys.stderr)
            sys.exit(1)
        a = p / n if c == 0 else p * c / (1 - (1 + c) ** (-n))
        s = 0.0
        for t in range(1, n + 1):
            s += a / (1 + i) ** t
        v = (1 - FEE) * s
        total += v
        print(f"{name} {a:.2f} {v:.2f}")
    print(f"TOTAL {total:.2f}")


main()
