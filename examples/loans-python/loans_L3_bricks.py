def is_zero(rate): return rate == 0
def equal_parts(principal, years): return principal / years
def annuity(principal, rate, years): return principal * rate / (1 - (1 + rate) ** -years)
def discounted(payment, market, t): return payment / (1 + market) ** t
def net(value, fee): return value * (1 - fee)
def add(total, value): return total + value
