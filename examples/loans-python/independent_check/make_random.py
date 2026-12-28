import os, random, sys
random.seed(2); os.makedirs(sys.argv[1], exist_ok=True)
for k in range(300):
    rows = [(random.choice('ABC') if k % 3 == 0 else f'L{i}', round(random.uniform(1e3, 3e5), 2), random.choice([0, round(random.uniform(.001, .12), 4)]), random.randint(1, 35)) for i in range(random.randint(1, 8))]
    random.shuffle(rows); open(f'{sys.argv[1]}/r{k:03}.csv', 'w').write('id,principal,rate,years\n' + ''.join(','.join(map(str, r)) + '\n' for r in rows))
