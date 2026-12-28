import csv
import sys
import loans_L3_bricks as K
def main(path, market, fee=0.01):
    loans = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            loans.append((row["id"], float(row["principal"]), float(row["rate"]), int(row["years"])))
    loans = sorted(loans)
    total = 0.0
    for loan_id, principal, rate, years in loans:
        if K.is_zero(rate):
            payment = K.equal_parts(principal, years)
        else:
            payment = K.annuity(principal, rate, years)
        value = 0.0
        for t in range(1, years + 1):
            value = K.add(value, K.discounted(payment, market, t))
        value = K.net(value, fee)
        total = K.add(total, value)
        print(f"{loan_id} {payment:.2f} {value:.2f}")
    print(f"TOTAL {total:.2f}")
main(sys.argv[1], float(sys.argv[2]))
