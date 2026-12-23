#!/bin/sh
# Copies new TinyFish fetch results into data/crawl41 and prints the next URL batches (Nirvana nightly rerun).
N=/home/user/website/tools/nightly; D=/home/user/website/data/crawl41
T=/root/.claude/projects/-home-user-website/00e308ad-6421-511d-9ea0-5286655512de/tool-results
[ -f $N/marker ] && for f in $(find $T -name '*.txt' -newer $N/marker); do head -c 30 $f | grep -q '"results"' && cp --update=none $f $D/; done
echo "files $(ls $D | wc -l) exhausted $(grep -l -i 'free_allowance_exhausted\|daily limit\|daily free Fetch' $D/* 2>/dev/null | wc -l)"
cd $N && python3 plan_nv.py ${1:-5} > $N/next.txt; head -1 $N/next.txt; grep '^[av] ' $N/next.txt | cut -c3-
