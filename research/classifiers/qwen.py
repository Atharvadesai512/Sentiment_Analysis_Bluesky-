"""Fixed-prompt, zero-shot classification with three constrained next-token choices."""
from pathlib import Path
import json
from research.common import R, ROOT, sha, setup

SPEC=R/"qwen_config.json"
CFG=json.loads(SPEC.read_text())
PROMPT=R/"classifiers/prompts"/CFG["prompt"]
WEIGHTS=ROOT/".cache/qwen35-08b"/CFG["revision"]


class Qwen:
    version=CFG["revision"]
    prompt_hash=sha(PROMPT)
    batch=CFG["batch_size"]

    def __init__(self, path: Path = WEIGHTS):
        import torch
        from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
        setup(True)
        self.prompt=PROMPT.read_text(encoding="utf-8").strip()
        self.tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,padding_side="left")
        ids=[self.tokenizer.encode(label,add_special_tokens=False) for label in CFG["labels"]]
        if any(len(v)!=1 for v in ids) or len({v[0] for v in ids})!=3:
            raise ValueError("Single-token constrained scoring is not available for this tokenizer")
        self.ids=[v[0] for v in ids]
        self.model=Qwen3_5ForConditionalGeneration.from_pretrained(
            path,local_files_only=True,dtype=torch.float32,attn_implementation="sdpa").eval()

    def classify(self, texts: list[str]) -> list[int | None]:
        import torch
        tok=self.tokenizer
        cleaned=[x.replace("<|","< |") for x in texts]
        pieces=tok(cleaned,add_special_tokens=False,truncation=True,max_length=CFG["max_post_tokens"])
        prompts=[tok.apply_chat_template(
            [{"role":"user","content":self.prompt.format(post=x)}],
            tokenize=False,add_generation_prompt=True,enable_thinking=False)
            for x in tok.batch_decode(pieces.input_ids,skip_special_tokens=True)]
        batch=tok(prompts,add_special_tokens=False,padding=True,return_tensors="pt")
        with torch.inference_mode():
            out=self.model(input_ids=batch.input_ids,attention_mask=batch.attention_mask,
                           logits_to_keep=1,use_cache=False)
            options=out.logits[:,-1,self.ids].float().log_softmax(dim=-1)
            return [int(row.argmax())-1 if torch.isfinite(row).all() else None for row in options]
