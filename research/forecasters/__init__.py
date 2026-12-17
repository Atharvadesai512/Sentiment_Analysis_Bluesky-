"""Adapters preserve the existing past-count median forecast calls."""
from research.common import ROOT,sha,setup
from research.device import require_cuda,check_residency
import numpy as np


class Forecasters:
    def __init__(self):
        from chronos import Chronos2Pipeline
        from timestral import TimestralForecaster
        setup(True)
        self.device=require_cuda()
        folder=ROOT/".cache"
        for name,expected in {"chronos-model":"ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42",
                              "timestral-28m":"dfc83c6220937ce5fc6687b35a4df94cd25e28a2cfe6fb92a23dad6301b2015d"}.items():
            if sha(folder/name/"model.safetensors")!=expected:
                raise ValueError(f"Unexpected weights for {name}")
        self.chronos=Chronos2Pipeline.from_pretrained(str(folder/"chronos-model"),device_map=str(self.device),local_files_only=True)
        self.timestral=TimestralForecaster.from_pretrained(folder/"timestral-28m",device=self.device,local_files_only=True)
        check_residency(self.chronos.model,self.device)
        check_residency(self.timestral.model,self.device)

    def predict(self,x,counts):
        import torch
        t=self.timestral.forecast(x,prediction_length=1,past_covariates=counts,clip_nonnegative=False).median.reshape(-1)
        if isinstance(t,torch.Tensor):
            t=t.detach().cpu().numpy()
        inputs=[dict(target=a[0],past_covariates={"count":b[0]}) for a,b in zip(x,counts)]
        q,_=self.chronos.predict_quantiles(inputs,prediction_length=1,quantile_levels=[.5],
                context_length=24,batch_size=16,cross_learning=False)
        return {"timestral":np.asarray(t),"chronos2":np.array([float(v.reshape(-1)[0]) for v in q])}
