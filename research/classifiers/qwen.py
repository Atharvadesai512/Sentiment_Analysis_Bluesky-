"""Fixed-prompt, zero-shot classification with three constrained next-token choices."""
from pathlib import Path
import json
from research.common import R, ROOT, sha, setup
from research.device import require_cuda, check_residency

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
        self.device=require_cuda()
        self.prompt=PROMPT.read_text(encoding="utf-8").strip()
        self.tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,padding_side="left")
        ids=[self.tokenizer.encode(label,add_special_tokens=False) for label in CFG["labels"]]
        if any(len(v)!=1 for v in ids) or len({v[0] for v in ids})!=3:
            raise ValueError("Single-token constrained scoring is not available for this tokenizer")
        self.ids=[v[0] for v in ids]
        self.model=Qwen3_5ForConditionalGeneration.from_pretrained(
            path,local_files_only=True,dtype=torch.float32,attn_implementation="sdpa").eval().to(self.device)
        check_residency(self.model,self.device)

    def classify(self, texts: list[str]) -> list[int | None]:
        import torch
        tok=self.tokenizer
        cleaned=[x.replace("<|","< |") for x in texts]
        pieces=tok(cleaned,add_special_tokens=False,truncation=True,max_length=CFG["max_post_tokens"])
        prompts=[tok.apply_chat_template(
            [{"role":"user","content":self.prompt.format(post=x)}],
            tokenize=False,add_generation_prompt=True,enable_thinking=False)
            for x in tok.batch_decode(pieces.input_ids,skip_special_tokens=True)]
        batch=tok(prompts,add_special_tokens=False,padding=True,return_tensors="pt").to(self.device)
        with torch.inference_mode():
            out=self.model(input_ids=batch.input_ids,attention_mask=batch.attention_mask,
                           logits_to_keep=1,use_cache=False)
            logits=out.logits[:,-1,self.ids]
            if logits.device != self.device:
                raise RuntimeError("Qwen logits returned on an unexpected device")
            options=logits.float().log_softmax(dim=-1)
            valid=torch.isfinite(options).all(dim=-1)
            choices=torch.where(valid,options.argmax(dim=-1)-1,2).cpu().tolist()
            return [v if v!=2 else None for v in choices]
