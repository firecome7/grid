#!/bin/bash
cd /home/admin/grid
for coin in ALLO WLD H; do
    nohup python3 -u grid_run.py $coin > /tmp/grid_$coin.log 2>&1 &
    sleep 3
done
echo "started"
