#merges a PEFT LoRA adapter into its base model and saves a plain Hugging Face folder, started by export.py
import argparse


def main():
    parser = argparse.ArgumentParser(description="merge a LoRA adapter into its base model")
    parser.add_argument("--base", required=True)
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    #rule 0: the heavy libraries are imported here so the other steps and the tests do not need them
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM
    from transformers import AutoTokenizer

    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.float16)
    model = PeftModel.from_pretrained(model, args.adapter)
    model = model.merge_and_unload()
    model.save_pretrained(args.out)
    tokenizer = AutoTokenizer.from_pretrained(args.base)
    tokenizer.save_pretrained(args.out)
    print(f"Saved the merged model to {args.out}")


if __name__ == "__main__":
    main()
