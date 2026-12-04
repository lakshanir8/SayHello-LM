#!/usr/bin/env python3
"""
Convert the greeting dataset into the files llama2.c's train.py expects.

Run this from INSIDE the llama2.c folder, with train.txt and val.txt next to it
(or pass their paths):

    python prepare_for_llama2c.py --vocab_size 1024

With a 1024 vocab the model is about 293K parameters (1.2 MB as float32).
It will:
  1. Train a small SentencePiece BPE tokenizer on train.txt
     (same settings llama2.c uses for its own custom vocab).
  2. Write data/tok1024.model        (tokenizer used by Python)
  3. Write data/tok1024/shard00.bin  (validation tokens; train.py uses shard 0 as val)
            data/tok1024/shard01.bin  (training tokens)
  4. Print how the control prefix is tokenized, so you can sanity check it.

Each greeting is stored as:  <BOS> token token token ...
run.c stops generating when the model emits BOS, so one greeting = one sequence.
"""
import argparse
import os
import random

import numpy as np
import sentencepiece as spm

ap = argparse.ArgumentParser()
ap.add_argument("--train", default="train.txt")
ap.add_argument("--val", default="val.txt")
ap.add_argument("--vocab_size", type=int, default=1024)
ap.add_argument("--oversample", type=int, default=3,
                help="repeat non-timeOfDay lines this many times in the training shard")
args = ap.parse_args()

V = args.vocab_size
DATA = "data"
os.makedirs(os.path.join(DATA, f"tok{V}"), exist_ok=True)
prefix = os.path.join(DATA, f"tok{V}")

train_lines = [l.strip() for l in open(args.train, encoding="utf-8") if l.strip()]
val_lines = [l.strip() for l in open(args.val, encoding="utf-8") if l.strip()]

# 1) tokenizer ---------------------------------------------------------------
corpus = os.path.join(DATA, "greetings_corpus.txt")
with open(corpus, "w", encoding="utf-8") as f:
    f.write("\n".join(train_lines + val_lines) + "\n")

spm.SentencePieceTrainer.train(
    input=corpus,
    model_prefix=prefix,
    model_type="bpe",
    vocab_size=V,
    self_test_sample_size=0,
    input_format="text",
    character_coverage=1.0,
    num_threads=os.cpu_count(),
    split_digits=True,
    allow_whitespace_only_pieces=True,
    byte_fallback=True,
    unk_surface=r" \342\201\207 ",
    normalization_rule_name="identity",
)
sp = spm.SentencePieceProcessor(model_file=prefix + ".model")
BOS = sp.bos_id()
assert BOS == 1, "llama2.c expects BOS id 1"


# 2) tokenise ----------------------------------------------------------------
def situation(line):
    # "<slot> <app> <situation> <tone> <region> text"
    return line.split(" ", 3)[2]


def encode(lines):
    toks = []
    for l in lines:
        toks.append(BOS)
        toks.extend(sp.encode(l))
    return np.array(toks, dtype=np.uint16)


random.seed(1)
boosted = []
for l in train_lines:
    boosted.extend([l] * (1 if situation(l) == "<timeOfDay>" else args.oversample))
random.shuffle(boosted)

val_arr = encode(val_lines)
train_arr = encode(boosted)
val_arr.tofile(os.path.join(prefix, "shard00.bin"))    # shard 0 = validation
train_arr.tofile(os.path.join(prefix, "shard01.bin"))  # the rest = training

print(f"\nvocab size       : {V}")
print(f"val tokens       : {len(val_arr):,}")
print(f"train tokens     : {len(train_arr):,}  (after x{args.oversample} oversampling of rare situations)")
print(f"avg tokens/line  : {len(train_arr) / len(boosted):.1f}")

# 3) sanity check ------------------------------------------------------------
demo = "<evening> <books> <timeOfDay> <humor> <in>"
print("\nHow a control prefix is tokenised:")
print(sp.encode(demo, out_type=str))
print("\nNext:")
print(f"  python tokenizer.py -t {prefix}.model      # writes {prefix}.bin for run.c")
