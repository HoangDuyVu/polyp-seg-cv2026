"""Release checkpoints: safetensors files on the Hugging Face Hub, and conversion from the
research checkpoints written by the original experiment scripts."""
from __future__ import annotations

import json
import re
from pathlib import Path


from .models import CoarseToFineNet, build_model

__all__ = ["HF_REPO_ID", "RELEASES", "save_release", "load_release", "from_pretrained",
           "convert_research_state_dict"]

HF_REPO_ID = "tduongvn/scope-polyp"
RELEASES = {
    "pvt-pranet": dict(file="pvt-pranet/model.safetensors", epoch=94),
    "scope": dict(file="scope/model.safetensors", epoch=47),
}
IMAGENET_FILE = "pretrained/pvt_v2_b2.pth"


def save_release(model: CoarseToFineNet, path: str | Path, metadata: dict) -> None:
    from safetensors.torch import save_file
    state = {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}
    meta = {k: json.dumps(v) if not isinstance(v, str) else v for k, v in metadata.items()}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    save_file(state, str(path), metadata=meta)


def load_release(path: str | Path, name: str | None = None) -> CoarseToFineNet:
    """Build the model named in the file metadata (or ``name``) and load its weights strictly."""
    from safetensors import safe_open
    from safetensors.torch import load_file
    with safe_open(str(path), framework="pt") as f:
        metadata = f.metadata() or {}
    name = name or metadata.get("model")
    if name is None:
        raise ValueError("model name missing from checkpoint metadata; pass name=")
    model = build_model(name)
    model.load_state_dict(load_file(str(path)), strict=True)
    model.release_metadata = metadata
    return model.eval()


def from_pretrained(name: str, repo_id: str = HF_REPO_ID, revision: str | None = None,
                    cache_dir: str | None = None, token: str | bool | None = None) -> CoarseToFineNet:
    """Download a released checkpoint (``pvt-pranet`` or ``scope``) and return the model in eval mode.

    The repository is private: authenticate first with ``hf auth login`` or pass ``token``.
    """
    from huggingface_hub import hf_hub_download
    if name not in RELEASES:
        raise ValueError(f"unknown release {name!r}; expected one of {sorted(RELEASES)}")
    path = hf_hub_download(repo_id, RELEASES[name]["file"], revision=revision,
                           cache_dir=cache_dir, token=token)
    return load_release(path, name)


# --------------------------------------------------------------------------------------
# Conversion from the research code base (state_dict keys of the experiment scripts).
# Dead tensors: the first adapter (stride-4 features are not used by either model) and,
# for SCOPE, the low-level branch of the fusion head whose output is replaced by zeros.
DEAD = re.compile(r"^(adapters\.0\.|network\.agg1\.conv5\.(low|filter)\.)")
RULES = [
    (r"^encoder\.", "encoder."),
    (r"^adapters\.([123])\.", lambda m: f"adapters.{int(m.group(1)) - 1}."),
    (r"^network\.rfb([234])_1\.", lambda m: f"rfb{m.group(1)}."),
    (r"^network\.agg1\.conv5\.high\.", "head.projection."),
    (r"^network\.agg1\.conv5\.phi\.", "head.block."),
    (r"^network\.agg1\.conv5\.q\.", "head.classifier."),
    (r"^network\.agg1\.conv5\.(weight|bias)$", lambda m: f"head.classifier.{m.group(1)}"),
    (r"^network\.agg1\.", "decoder."),
    (r"^network\.ra([234])_conv([1-5])\.", lambda m: f"ra{m.group(1)}.layers.{int(m.group(2)) - 1}."),
]


def convert_research_state_dict(state: dict) -> tuple[dict, list[str]]:
    """Map a research ``state_dict`` to the release layout. Returns (state, dropped_keys).

    Raises if a key matches no rule; dropped keys are only the documented dead tensors.
    """
    converted, dropped = {}, []
    for key, value in state.items():
        if DEAD.match(key):
            dropped.append(key)
            continue
        for pattern, target in RULES:
            m = re.match(pattern, key)
            if m:
                prefix = target(m) if callable(target) else target
                converted[prefix + key[m.end():]] = value
                break
        else:
            raise KeyError(f"no conversion rule for {key}")
    return converted, dropped
