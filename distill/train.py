#step three, fine tune a small base model per role with LoRA, MLX on Apple Silicon, PEFT elsewhere, resumable
import argparse
import importlib.util
import json
import math
import platform
import re
import sys
from pathlib import Path

#rule 0: importing common puts the backend and bench folders on the import path
import common

checkpointPattern = re.compile(r"^(\d+)_adapters\.safetensors$")


#mlx on a mac with an apple chip, peft on anything else
def detectEngine():
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        return "mlx"
    return "peft"


#the highest step of the checkpoints in an adapter folder, 0 when there are none
def lastStep(adapterDir):
    best = 0
    if not adapterDir.exists():
        return 0
    for f in adapterDir.iterdir():
        found = checkpointPattern.match(f.name)
        if found:
            best = max(best, int(found.group(1)))
    return best


#a yaml text of flat values and one nested dict of values, enough for the mlx config file
def yamlText(values):
    lines = []
    for key in values:
        value = values[key]
        if isinstance(value, dict):
            lines.append(f"{key}:")
            for inner in value:
                lines.append(f"  {inner}: {yamlValue(value[inner])}")
        else:
            lines.append(f"{key}: {yamlValue(value)}")
    return "\n".join(lines) + "\n"


#one yaml scalar
def yamlValue(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value))


#the number of training steps of a role for the given number of examples
def stepsFor(count, epochs, batchSize):
    return max(1, math.ceil(count * epochs / batchSize))


#the settings of one role, everything both engines need
def roleSettings(role, config, count, baseModel, dataDir, workDir):
    spec = config["train"]
    return {"role": role, "model": baseModel, "data": str(dataDir / role), "adapters": str(workDir / role / "adapters"),
            "epochs": spec["epochs"], "batchSize": spec["batchSize"], "learningRate": spec["learningRate"],
            "numLayers": spec["numLayers"], "rank": spec["rank"], "scale": spec["scale"],
            "dropout": spec["dropout"], "seed": spec["seed"], "saveEvery": spec["saveEvery"],
            "stepsPerEval": spec["stepsPerEval"], "maxSeqLength": spec["maxSeqLength"][role],
            "iters": stepsFor(count, spec["epochs"], spec["batchSize"]), "examples": count}


#the mlx config file values, command line flags would override them
def mlxValues(s, resumeFile, iters):
    values = {"model": s["model"], "train": True, "data": s["data"], "fine_tune_type": "lora",
              "num_layers": s["numLayers"], "batch_size": s["batchSize"], "iters": iters,
              "learning_rate": s["learningRate"], "max_seq_length": s["maxSeqLength"], "mask_prompt": True,
              "grad_checkpoint": True, "adapter_path": s["adapters"], "save_every": s["saveEvery"],
              "steps_per_eval": s["stepsPerEval"], "val_batches": 10, "seed": s["seed"]}
    if resumeFile:
        values["resume_adapter_file"] = resumeFile
    values["lora_parameters"] = {"rank": s["rank"], "scale": s["scale"], "dropout": s["dropout"]}
    return values


#the command that trains one role, returns the command and the config file text it needs
def buildMlx(s, fresh):
    adapterDir = Path(s["adapters"])
    done = lastStep(adapterDir)
    resumeFile = ""
    iters = s["iters"]
    if done > 0 and not fresh and (adapterDir / "adapters.safetensors").exists():
        resumeFile = str(adapterDir / "adapters.safetensors")
        iters = max(1, s["iters"] - done)
    configPath = Path(s["adapters"]).parent / "mlx.yaml"
    command = [sys.executable, "-m", "mlx_lm.lora", "--config", str(configPath)]
    return command, configPath, yamlText(mlxValues(s, resumeFile, iters))


#the command that trains one role with peft, the settings go in a json file for peftTrain.py
def buildPeft(s, fresh):
    configPath = Path(s["adapters"]).parent / "peft.json"
    command = [sys.executable, str(common.here / "peftTrain.py"), "--config", str(configPath)]
    if not fresh:
        command.append("--resume")
    return command, configPath, json.dumps(s, indent=2)


#the finished state of a role is kept so a rerun skips it
def stateFile(s):
    return Path(s["adapters"]).parent / "train_state.json"


#the estimated minutes for the training tokens of a role
def minutesFor(tokens, epochs, speed):
    return tokens * epochs / speed / 60


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="fine tune a small base model per role with LoRA")
    common.addCommon(parser)
    parser.add_argument("--engine", default="", help="mlx or peft, default detected from the machine")
    parser.add_argument("--base", default="", help="base model, default from the config")
    parser.add_argument("--fresh", action="store_true", help="ignore earlier adapters and train again")
    return parser.parse_args(argv)


#train every role, recorder collects the commands instead of running them, detect picks the engine in tests
def main(argv=None, recorder=None, detect=detectEngine):
    args = parseArgs(argv)
    config = common.loadConfig(args.config)
    roles = common.pickRoles(args.roles)
    if config is None or roles is None:
        return 1
    engine = args.engine or config["train"]["engine"]
    if engine == "auto":
        engine = detect()
    if engine not in ("mlx", "peft"):
        print(f"Unknown engine {engine}, use mlx or peft")
        return 1
    if engine == "mlx" and recorder is None and not args.dryRun and importlib.util.find_spec("mlx_lm") is None:
        print("mlx-lm is not installed, run: pip install 'mlx-lm[train]'")
        return 1
    base = args.base or config["base"]["hf"]
    dataDir = common.folderOf(config, "data")
    workDir = common.folderOf(config, "work", make=not args.dryRun)
    speed = config["train"]["tokensPerSecond"]
    print(f"Engine {engine}, base model {base}")
    totalMinutes = 0.0
    for role in roles:
        count = len(common.readJsonl(dataDir / role / "train.jsonl"))
        if count == 0:
            print(f"{role}: no training examples, run filter first")
            continue
        s = roleSettings(role, config, count, base, dataDir, workDir)
        stats = {}
        statsPath = dataDir / role / "stats.json"
        if statsPath.exists():
            stats = json.loads(statsPath.read_text())
        minutes = minutesFor(stats.get("trainTokens", 0), s["epochs"], speed)
        totalMinutes += minutes
        print(f"{role}: {count} examples, {s['iters']} steps, about {minutes:.0f} minutes at {speed} tokens/s")
        if stateFile(s).exists() and not args.fresh:
            print(f"{role}: already trained, use --fresh to train again")
            continue
        if engine == "mlx":
            command, configPath, text = buildMlx(s, args.fresh)
        else:
            command, configPath, text = buildPeft(s, args.fresh)
        if args.dryRun:
            print(f"config file {configPath}:\n{text}")
        if not args.dryRun:
            configPath.parent.mkdir(parents=True, exist_ok=True)
            configPath.write_text(text)
        code = common.runCommand(command, args.dryRun, recorder)
        if code != 0:
            print(f"{role}: training failed with code {code}, run again to resume")
            return code
        if not args.dryRun:
            stateFile(s).write_text(json.dumps({"done": True, "iters": s["iters"], "engine": engine}))
    print(f"Estimated total about {totalMinutes:.0f} minutes ({totalMinutes / 60:.1f} hours)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
