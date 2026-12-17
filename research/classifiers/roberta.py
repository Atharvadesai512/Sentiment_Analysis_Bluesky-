"""Pinned TweetEval-trained Twitter RoBERTa with archived preprocessing."""
from pathlib import Path
from research.common import setup
from research.device import require_cuda,check_residency


class Roberta:
    version="3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7"
    prompt_hash="none"
    batch=32

    def __init__(self):
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        setup(True)
        self.device=require_cuda()
        path=Path.home()/".cache/huggingface/hub/models--cardiffnlp--twitter-roberta-base-sentiment-latest/snapshots"/self.version
        self.tok=AutoTokenizer.from_pretrained(path,local_files_only=True)
        self.model=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True).eval().to(self.device)
        check_residency(self.model,self.device)
        self.mapping={int(i):{"positive":1,"neutral":0,"negative":-1}[s.lower()]
                      for i,s in self.model.config.id2label.items()}

    def classify(self,texts):
        import torch
        with torch.inference_mode():
            tokens=self.tok(texts,padding=True,truncation=True,max_length=128,return_tensors="pt")
            logits=self.model(**tokens.to(self.device)).logits
            if logits.device != self.device:
                raise RuntimeError("RoBERTa logits returned on an unexpected device")
            valid=torch.isfinite(logits).all(dim=1).cpu().tolist()
            return [self.mapping[i] if ok else None for ok,i in zip(valid,logits.argmax(dim=1).cpu().tolist(),strict=True)]
