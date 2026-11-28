#the PEFT LoRA trainer for machines without MLX, started by train.py, needs torch, transformers, peft and datasets
import argparse
import json
from pathlib import Path


#the tokens and labels of one chat example, only the last assistant message is learned
def encode(tokenizer, messages, maxLength):
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=True, add_generation_prompt=True)
    full = tokenizer.apply_chat_template(messages, tokenize=True)
    if isinstance(prompt, dict):
        prompt = prompt["input_ids"]
        full = full["input_ids"]
    labels = list(full)
    for i in range(min(len(prompt), len(labels))):
        labels[i] = -100
    return {"input_ids": full[:maxLength], "labels": labels[:maxLength], "attention_mask": [1] * len(full[:maxLength])}


#the examples of a json lines file as encoded rows
def loadRows(path, tokenizer, maxLength):
    rows = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            rows.append(encode(tokenizer, json.loads(line)["messages"], maxLength))
    return rows


def main():
    parser = argparse.ArgumentParser(description="LoRA fine tuning with PEFT")
    parser.add_argument("--config", required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    s = json.loads(Path(args.config).read_text())
    #rule 0: the heavy libraries are imported here so the other steps and the tests do not need them
    import torch
    from peft import LoraConfig
    from peft import get_peft_model
    from transformers import AutoModelForCausalLM
    from transformers import AutoTokenizer
    from transformers import DataCollatorForSeq2Seq
    from transformers import Trainer
    from transformers import TrainingArguments

    tokenizer = AutoTokenizer.from_pretrained(s["model"])
    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    model = AutoModelForCausalLM.from_pretrained(s["model"], torch_dtype=dtype)
    lora = LoraConfig(r=s["rank"], lora_alpha=s["rank"] * 2, lora_dropout=s["dropout"], task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    model = get_peft_model(model, lora)
    train = loadRows(Path(s["data"]) / "train.jsonl", tokenizer, s["maxSeqLength"])
    out = Path(s["adapters"])
    trainArgs = TrainingArguments(output_dir=str(out / "checkpoints"), num_train_epochs=s["epochs"],
                                  per_device_train_batch_size=s["batchSize"], learning_rate=s["learningRate"],
                                  save_steps=s["saveEvery"], logging_steps=10, seed=s["seed"], report_to=[],
                                  gradient_checkpointing=True, bf16=torch.cuda.is_available(), save_total_limit=2)
    collator = DataCollatorForSeq2Seq(tokenizer, padding=True, label_pad_token_id=-100)
    trainer = Trainer(model=model, args=trainArgs, train_dataset=train, data_collator=collator)
    resume = False
    if args.resume and (out / "checkpoints").exists() and list((out / "checkpoints").glob("checkpoint-*")):
        resume = True
    trainer.train(resume_from_checkpoint=resume)
    model.save_pretrained(str(out))
    tokenizer.save_pretrained(str(out))
    print(f"Saved adapter to {out}")


if __name__ == "__main__":
    main()
