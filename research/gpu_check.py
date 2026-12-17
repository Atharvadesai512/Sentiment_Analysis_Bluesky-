"""Accelerator smoke tests using synthetic inputs only. Never load trial observations."""
import gc
import json
import numpy as np
from research.common import R, setup, manifest, CONFIG
from research.device import require_cuda,check_residency


def main():
    import torch
    setup(True)
    device=require_cuda()
    torch.cuda.reset_peak_memory_stats()
    info={}
    texts=["Synthetic test example.", "This is a good test.", "This is a bad test."]
    from research.classifiers import Qwen,Roberta
    from research.forecasters import Forecasters
    for cls in (Qwen,Roberta):
        task=cls()
        check_residency(task.model,device)
        result=task.classify(texts)
        if len(result)!=len(texts) or not set(result).issubset({-1,0,1}):
            raise RuntimeError("Synthetic classifier check failed")
        info[cls.__name__]=dict(device=str(device),synthetic_batch=len(result))
        del task
        gc.collect()
        torch.cuda.empty_cache()
    models=Forecasters()
    # Observe real input tensors at parameterized layers, not just the requested device flag.
    handles=[]
    def watch(name):
        def record(module,inputs):
            for x in inputs:
                if isinstance(x,torch.Tensor):
                    if x.device!=device:
                        raise RuntimeError(f"{name} tried to execute on {x.device}")
                    info[name]=dict(device=str(x.device),verified_layer=type(module).__name__)
        return record
    for name,network in [("Timestral",models.timestral.model),("Chronos-2",models.chronos.model)]:
        check_residency(network,device)
        for layer in network.modules():
            if isinstance(layer,torch.nn.Linear):
                handles.append(layer.register_forward_pre_hook(watch(name)))
    try:
        shape=(2,1,24)
        predictions=models.predict(np.linspace(-.2,.2,48,dtype=np.float32).reshape(shape),
                                   np.full(shape,17,dtype=np.float32))
        torch.cuda.synchronize()
        if set(predictions)!={"timestral","chronos2"} or not all(
                len(arr)==2 and np.isfinite(arr).all() for arr in predictions.values()):
            raise RuntimeError("Synthetic forward pass failed")
        if len(info)!=4:
            raise RuntimeError(f"Could not confirm all four models: {list(info)}")
    finally:
        for handle in handles:
            handle.remove()
    out=R/"results/gpu_check"
    out.mkdir(exist_ok=True,parents=True)
    (out/"devices.json").write_text(json.dumps(info,indent=2))
    print(json.dumps(manifest(out,CONFIG,scope="Synthetic CUDA checks only",verified=info),indent=2))


if __name__=="__main__":
    main()
