"""Pinned TweetEval-trained Twitter RoBERTa with archived preprocessing."""
from pathlib import Path
from research.common import setup


class Roberta:
    version="3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7"
    prompt_hash="none"
    batch=32

    def __init__(self):
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        setup(True)
        path=Path.home()/".cache/huggingface/hub/models--cardiffnlp--twitter-roberta-base-sentiment-latest/snapshots"/self.version
        self.tok=AutoTokenizer.from_pretrained(path,local_files_only=True)
        self.model=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True).eval()
        self.mapping={int(i):{"positive":1,"neutral":0,"negative":-1}[s.lower()]
                      for i,s in self.model.config.id2label.items()}

    def classify(self,texts):
        import torch
        with torch.inference_mode():
            tokens=self.tok(texts,padding=True,truncation=True,max_length=128,return_tensors="pt")
            return [self.mapping[i] for i in self.model(**tokens).logits.argmax(dim=1).tolist()]
