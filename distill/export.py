#step four, fuse the adapter, convert to GGUF, quantise, write a Modelfile and create the Ollama model
import argparse
import json
import sys
from pathlib import Path

#rule 0: importing common puts the backend and bench folders on the import path
import common

#the ChatML template of the Qwen family as an ollama Modelfile template
chatmlTemplate = '''{{- range $i, $_ := .Messages }}
{{- $last := eq (len (slice $.Messages $i)) 1 -}}
<|im_start|>{{ .Role }}
{{ .Content }}<|im_end|>
{{ if $last }}<|im_start|>assistant
{{ end }}
{{- end }}'''
templates = {"chatml": chatmlTemplate}
stopTokens = {"chatml": ["<|im_end|>", "<|im_start|>"]}
#gigabytes per billion parameters of each file type, used for the disk estimate
gbPerBillion = {"f16": 2.0, "Q4_K_M": 0.61, "Q8_0": 1.06}


#the name of the ollama model of a role
def modelName(config, role):
    return config["export"]["namePrefix"] + role


#the paths of the files of one role
def pathsFor(config, role):
    work = common.folderOf(config, "work", make=False) / role
    name = modelName(config, role)
    return {"work": work, "adapters": work / "adapters", "fused": work / "fused", "gguf": work / "gguf",
            "f16": work / "gguf" / f"{name}-f16.gguf", "modelfile": work / "Modelfile", "name": name}


#the Modelfile text for a role, the file name is relative so the folder can be moved
def modelfileText(config, fileName):
    kind = config["base"]["template"]
    lines = [f"FROM ./gguf/{fileName}", f'TEMPLATE """{templates[kind]}"""']
    for token in stopTokens[kind]:
        lines.append(f'PARAMETER stop "{token}"')
    lines.append(f"PARAMETER temperature {config['export']['temperature']}")
    lines.append(f"PARAMETER num_ctx {config['export']['numCtx']}")
    return "\n".join(lines) + "\n"


#the commands that fuse the adapter into the base model, by the engine that trained it
def fuseCommand(engine, base, p):
    if engine == "mlx":
        return [sys.executable, "-m", "mlx_lm.fuse", "--model", base, "--adapter-path", str(p["adapters"]),
                "--save-path", str(p["fused"])]
    return [sys.executable, str(common.here / "peftMerge.py"), "--base", base, "--adapter", str(p["adapters"]),
            "--out", str(p["fused"])]


#the engine a role was trained with, read from its state file
def engineOf(p, fallback):
    path = p["work"] / "train_state.json"
    if path.exists():
        return json.loads(path.read_text()).get("engine", fallback)
    return fallback


#the commands of one role in order, as a list of (label, command)
def planRole(config, role, base, engine, create):
    p = pathsFor(config, role)
    spec = config["export"]
    llama = Path(spec["llamaCppDir"]).expanduser()
    steps = [("fuse", fuseCommand(engine, base, p))]
    convert = [sys.executable, str(llama / "convert_hf_to_gguf.py"), str(p["fused"]), "--outfile", str(p["f16"]),
               "--outtype", "f16"]
    steps.append(("convert", convert))
    for quant in spec["quants"]:
        out = p["gguf"] / f"{p['name']}-{quant}.gguf"
        steps.append((f"quantise {quant}", [spec["quantize"], str(p["f16"]), str(out), quant]))
    if create:
        steps.append(("ollama create", ["ollama", "create", p["name"], "-f", str(p["modelfile"])]))
    return p, steps


#the disk the files of one role need, in gigabytes
def diskGb(config):
    billions = config["base"]["paramsB"]
    total = billions * gbPerBillion["f16"] * 2
    for quant in config["export"]["quants"]:
        total += billions * gbPerBillion.get(quant, 1.0)
    return total


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="fuse, convert, quantise and create the ollama models")
    common.addCommon(parser)
    parser.add_argument("--base", default="", help="base model, default from the config")
    parser.add_argument("--create", action="store_true", help="also run ollama create, otherwise it is only printed")
    return parser.parse_args(argv)


#export every role, recorder collects the commands instead of running them
def main(argv=None, recorder=None):
    args = parseArgs(argv)
    config = common.loadConfig(args.config)
    roles = common.pickRoles(args.roles)
    if config is None or roles is None:
        return 1
    base = args.base or config["base"]["hf"]
    spec = config["export"]
    if config["base"]["template"] not in templates:
        print(f"No Modelfile template for {config['base']['template']}, add it to export.py")
        return 1
    print(f"About {diskGb(config):.1f} GB of disk per role for the fused, f16 and quantised files")
    for role in roles:
        probe = pathsFor(config, role)
        if not probe["adapters"].exists() and not args.dryRun and recorder is None:
            print(f"{role}: no adapter in {probe['adapters']}, run train first")
            continue
        p, steps = planRole(config, role, base, engineOf(probe, "mlx"), args.create)
        if not args.dryRun:
            p["gguf"].mkdir(parents=True, exist_ok=True)
        keepFile = f"{p['name']}-{spec['keep']}.gguf"
        text = modelfileText(config, keepFile)
        if args.dryRun:
            print(f"Modelfile for {p['name']}:\n{text}")
        else:
            p["modelfile"].write_text(text)
        for label, command in steps:
            print(f"{role}: {label}")
            where = None
            if label == "ollama create" and p["work"].exists():
                where = str(p["work"])
            code = common.runCommand(command, args.dryRun, recorder, where)
            if code != 0:
                print(f"{role}: {label} failed with code {code}")
                return code
        if not args.create:
            print(f"{role}: to create the model run: ollama create {p['name']} -f {p['modelfile']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
