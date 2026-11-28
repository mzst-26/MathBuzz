#step two, keep the examples that pass the deterministic checks, drop duplicates and split train and validation
import argparse
import json
import random
import re
import sys
import zlib

#rule 0: importing common puts the backend and bench folders on the import path
import common
import replyChecks

sketchSize = 32
charsPerToken = 3.2


#the bottom k sketch of the word four grams of a text, two similar texts share most of it
def sketchOf(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    grams = set()
    if len(words) < 4:
        grams.add(zlib.crc32(" ".join(words).encode("utf-8")))
    for i in range(len(words) - 3):
        grams.add(zlib.crc32(" ".join(words[i:i + 4]).encode("utf-8")))
    return set(sorted(grams)[:sketchSize])


#the estimated overlap of two sketches
def overlap(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a), len(b))


#the estimated number of tokens of a training example
def tokenGuess(messages):
    total = 0
    for m in messages:
        total += len(m["content"])
    return int(total / charsPerToken)


#the kept examples of a role and the rejected ones with their reasons
def checkRole(role, rows, config):
    limits = config["filter"]["tutorWords"]
    maxTokens = config["train"]["maxSeqLength"][role]
    threshold = config["filter"]["nearDuplicate"]
    kept = []
    rejected = []
    sketches = []
    seen = set()
    for row in rows:
        problems, target = replyChecks.checkReplyFor(role, row["reply"], row["meta"], limits)
        if problems:
            rejected.append({"id": row["id"], "reasons": problems})
            continue
        messages = row["student"] + [{"role": "assistant", "content": target}]
        if tokenGuess(messages) > maxTokens:
            rejected.append({"id": row["id"], "reasons": [f"longer than {maxTokens} tokens"]})
            continue
        if target in seen:
            rejected.append({"id": row["id"], "reasons": ["exact duplicate"]})
            continue
        sketch = sketchOf(target)
        near = False
        for other in sketches:
            if overlap(sketch, other) >= threshold:
                near = True
                break
        if near:
            rejected.append({"id": row["id"], "reasons": ["near duplicate"]})
            continue
        seen.add(target)
        sketches.append(sketch)
        kept.append({"id": row["id"], "topic": row["topic"], "messages": messages, "meta": row["meta"],
                     "teacher": row["teacher"]})
    return kept, rejected


#split the examples by topic so a held out topic never leaks into training
def splitByTopic(kept, fraction, seed):
    found = set()
    for item in kept:
        found.add(item["topic"])
    topics = sorted(found)
    rng = random.Random(seed)
    rng.shuffle(topics)
    count = round(len(topics) * fraction)
    if len(topics) >= 2:
        count = min(max(count, 1), len(topics) - 1)
    held = set(topics[:count])
    train = []
    valid = []
    for item in kept:
        if item["topic"] in held:
            valid.append(item)
        else:
            train.append(item)
    rng.shuffle(train)
    return train, valid


#the counts of each rejection reason
def reasonCounts(rejected):
    counts = {}
    for r in rejected:
        for reason in r["reasons"]:
            key = reason[:70]
            counts[key] = counts.get(key, 0) + 1
    return counts


#write the files of one role and return its stats
def writeRole(role, kept, rejected, config, dataDir, dryRun):
    train, valid = splitByTopic(kept, config["filter"]["validFraction"], config["filter"]["seed"])
    tokens = 0
    for item in train:
        tokens += tokenGuess(item["messages"])
    stats = {"role": role, "kept": len(kept), "rejected": len(rejected), "train": len(train), "valid": len(valid),
             "trainTokens": tokens, "reasons": reasonCounts(rejected)}
    if dryRun:
        return stats
    folder = dataDir / role
    trainRows = []
    for item in train:
        trainRows.append({"messages": item["messages"]})
    validRows = []
    metaRows = []
    for item in valid:
        validRows.append({"messages": item["messages"]})
        metaRows.append({"id": item["id"], "meta": item["meta"], "teacher": item["teacher"]})
    common.writeJsonl(folder / "train.jsonl", trainRows)
    common.writeJsonl(folder / "valid.jsonl", validRows)
    common.writeJsonl(folder / "valid.meta.jsonl", metaRows)
    common.writeJsonl(dataDir / "rejected" / f"{role}.jsonl", rejected)
    (folder / "stats.json").write_text(json.dumps(stats, indent=2))
    return stats


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="filter, dedupe and split the generated examples")
    common.addCommon(parser)
    return parser.parse_args(argv)


def main(argv=None):
    args = parseArgs(argv)
    config = common.loadConfig(args.config)
    roles = common.pickRoles(args.roles)
    if config is None or roles is None:
        return 1
    dataDir = common.folderOf(config, "data")
    for role in roles:
        rows = common.readJsonl(dataDir / "raw" / f"{role}.jsonl")
        if not rows:
            print(f"{role}: no raw examples, run generate first")
            continue
        kept, rejected = checkRole(role, rows, config)
        stats = writeRole(role, kept, rejected, config, dataDir, args.dryRun)
        print(f"{role}: raw {len(rows)}, kept {stats['kept']}, train {stats['train']}, valid {stats['valid']}, "
              f"about {stats['trainTokens']} training tokens")
        for reason in stats["reasons"]:
            print(f"    rejected {stats['reasons'][reason]} for: {reason}")
    if args.dryRun:
        print("Dry run, nothing was written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
