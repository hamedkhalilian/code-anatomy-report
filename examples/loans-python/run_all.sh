#!/bin/sh
# usage: sh run_all.sh [SCRIPTS_FOLDER]
cd "$(dirname "$0")"
set -e
S=${1:-../../claude-skill/code-anatomy-report/scripts}
S=$(cd "$S" && pwd)
cp "$S/../assets/anatomy.sty" .
rm -rf work pages; mkdir -p work figs; cp source/loans.py sample/*.csv work/
cd work
python3 "$S/trace_python.py" loans.py --out ../flow.json -- loans.csv 0.03 > ../sample/out_normal.txt
for s in empty equal_ids; do python3 loans.py $s.csv 0.03 > ../sample/out_$s.txt; done
rc=0; python3 loans.py bad.csv 0.03 2> err.txt || rc=$?; { tail -1 err.txt; echo "exit code $rc"; } > ../sample/out_error.txt
python3 "$S/deletion_test.py" loans.py --cmd "python3 loans.py loans.csv 0.03" --out ../deletion.json
python3 "$S/effects.py" --cmd "python3 loans.py {file} {market}" --set market=0.03 --file file=loans.csv --cols principal,rate,years --out ../effects.csv
sed 's/fee=0.01/fee=0.0101/' loans.py > fee.py; python3 fee.py loans.csv 0.03 | tail -1 > ../sample/out_fee.txt
python3 -c "import loans; loans.annuity(1000, 1e-17, 5)" 2> tiny.txt || tail -1 tiny.txt > ../sample/out_tiny_rate.txt
python3 loans.py loans.csv -1 2>&1 | tail -1 > ../sample/out_market_minus_one.txt || true
python3 -c "import time,subprocess as s;t=time.time();s.run(['python3','loans.py','loans.csv','0.03'],stdout=-3);print(f'{time.time()-t:.2f} s%')" > ../sample/time.txt
cd ..
python3 independent_check/make_random.py work/random
python3 "$S/compare_programs.py" --a "python3 source/loans.py {file} 0.03" --b "python3 independent_check/program.py {file} 0.03" --out sample/out_random.txt work/random/*.csv
python3 -c "import csv,glob;n=sum(len({r['id'] for r in R})<len(R) for R in (list(csv.DictReader(open(f))) for f in glob.glob('work/random/*.csv')));print(f'{n} of the files contain a repeated name.')" >> sample/out_random.txt
for s in loans empty equal_ids; do python3 loans_L2_backbone.py sample/$s.csv 0.03 > work/b_$s.txt; done
cmp work/b_loans.txt sample/out_normal.txt; cmp work/b_empty.txt sample/out_empty.txt; cmp work/b_equal_ids.txt sample/out_equal_ids.txt; echo "backbone: same output on 3 samples"
python3 "$S/brick_usage.py" loans_L2_backbone.py loans_L3_bricks.py --elements elements.csv --tex figs/usage.tex -- sample/loans.csv 0.03
python3 brick_tests.py > sample/out_bricks.txt
python3 "$S/check_partition.py" block_inventory.csv --root source --tex code_report.tex > sample/out_partition.txt
python3 "$S/make_values.py" flow.json deletion.json > figs/values.tex
python3 merge_effects.py
python3 "$S/flow_to_tikz.py" flow.json --deletion deletion.json --out figs
python3 "$S/level_figures.py" --blocks block_inventory.csv --elements elements.csv --bricks brick_inventory.csv --backbone loans_L2_backbone.py --root source --out figs
python3 "$S/csv_to_tex.py" variable_inventory.csv --mono name --require enters_by,declared_type,observed_type,unit,default,allowed,if_missing_or_wrong,effect --widths 1.7,1.6,1.9,1.4,2,1.2,2.3,2.4,1.5,1.5 > figs/vars.tex
python3 "$S/csv_to_tex.py" observed.csv --mono function,name --widths 2,1.6,2,.8,3.4 > figs/observed.tex
python3 "$S/csv_to_tex.py" gates.csv --cols nr,gate,result,evidence --widths .4,4.4,1.1,3.6 > figs/gates.tex
for i in 1 2 3; do pdflatex -interaction=nonstopmode code_report.tex > /dev/null || true; done
python3 "$S/check_pdf.py" code_report.pdf --png pages
