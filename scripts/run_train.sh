#!/bin/bash
cd /tmp/llama2.c
INIT=${1:-scratch}
timeout ${2:-100} ../v/bin/python -u train.py --out_dir=out_en --device=cpu --compile=False --dtype=float32 --vocab_source=custom --vocab_size=1024 --dim=64 --n_layers=5 --n_heads=8 --n_kv_heads=4 --multiple_of=4 --max_seq_len=64 --batch_size=128 --gradient_accumulation_steps=1 --learning_rate=1e-3 --dropout=0.1 --weight_decay=0.01 --beta2=0.99 --warmup_iters=100 --max_iters=${MAXIT:-2000} --eval_interval=40 --eval_iters=20 --init_from=$INIT 2>&1 > log_last.txt 2>&1; grep -E "val loss|step" log_last.txt | tail -2; grep -c . log_last.txt
