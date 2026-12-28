import csv, re
eff = {r['input']: r['effect'] + (' for +1' if r['change'] == '+1' else '') for r in csv.DictReader(open('effects.csv'))}
base = float(open('sample/out_normal.txt').read().split()[-1]); eff['fee'] = f"{(float(open('sample/out_fee.txt').read().split()[-1]) / base - 1) * 100:+.3f} %"
t = open('variable_inventory_base.csv').read(); t = re.sub(r'EFF:(\w+)', lambda m: eff[m[1]], t); open('variable_inventory.csv', 'w').write(t)
