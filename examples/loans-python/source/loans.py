"""Price a small loan book from a CSV file."""
import csv
import sys


def read_loans(path):
    loans = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            loans.append((row["id"], float(row["principal"]), float(row["rate"]), int(row["years"])))
    loans = sorted(loans)
    return loans


def annuity(principal, rate, years):
    if rate == 0:
        return principal / years
    return principal * rate / (1 - (1 + rate) ** -years)


def present_value(payment, years, market):
    value = 0.0
    for t in range(1, years + 1):
        value += payment / (1 + market) ** t
    return value


def main(path, market, fee=0.01):
    loans = read_loans(path)
    loans = sorted(loans)
    total = 0.0
    for loan_id, principal, rate, years in loans:
        if years <= 0:
            raise ValueError(f"{loan_id}: years must be positive")
        payment = annuity(principal, rate, years)
        value = present_value(payment, years, market)
        value = value * (1 - fee)
        total += value
        print(f"{loan_id} {payment:.2f} {value:.2f}")
    print(f"TOTAL {total:.2f}")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]))
