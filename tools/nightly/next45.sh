#!/bin/sh
N=/home/user/website/tools/nightly; D=/home/user/website/data/crawl45
T=/root/.claude/projects/-home-user-website/00e308ad-6421-511d-9ea0-5286655512de/tool-results
[ -f $N/marker45 ] && for f in $(find $T -name '*.txt' -newer $N/marker45); do head -c 30 $f | grep -q '"results"' && cp --update=none $f $D/; done
echo "files $(ls $D | wc -l) exhausted $(grep -l -i 'free_allowance_exhausted\|daily limit\|daily free Fetch' $D/* 2>/dev/null | wc -l)"
cd $N && python3 plan_labels45.py ${1:-5}
