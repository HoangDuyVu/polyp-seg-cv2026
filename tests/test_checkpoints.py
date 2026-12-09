import pytest
import torch

from scope_polyp.checkpoints import convert_research_state_dict, load_release, save_release
from scope_polyp.models import build_model


def research_keys(model_name):
    """Representative keys of the research layout for every rule."""
    keys = ["encoder.patch_embed1.proj.weight", "adapters.0.weight", "adapters.1.weight",
            "adapters.3.weight", "network.rfb2_1.branch0.0.conv.weight",
            "network.agg1.conv_upsample1.conv.weight", "network.ra4_conv5.bn.running_var",
            "network.ra2_conv1.conv.weight"]
    if model_name == "scope":
        keys += ["network.agg1.conv5.high.0.weight", "network.agg1.conv5.low.1.running_mean",
                 "network.agg1.conv5.phi.1.1.bias", "network.agg1.conv5.q.weight",
                 "network.agg1.conv5.filter.0.weight"]
    else:
        keys += ["network.agg1.conv5.weight", "network.agg1.conv5.bias"]
    return keys


@pytest.mark.parametrize("name", ["pvt-pranet", "scope"])
def test_conversion_targets_exist(name):
    own = set(build_model(name).state_dict())
    converted, dropped = convert_research_state_dict({k: torch.zeros(1) for k in research_keys(name)})
    assert set(converted) <= own
    assert all(k.startswith(("adapters.0.", "network.agg1.conv5.low", "network.agg1.conv5.filter"))
               for k in dropped)
    assert "adapters.2.weight" in converted and "ra4.layers.4.bn.running_var" in converted


def test_unknown_key_is_rejected():
    with pytest.raises(KeyError):
        convert_research_state_dict({"network.unexpected": torch.zeros(1)})


def test_release_round_trip(tmp_path):
    pytest.importorskip("safetensors")
    torch.manual_seed(0)
    model = build_model("scope").eval()
    path = tmp_path / "model.safetensors"
    save_release(model, path, dict(model="scope", epoch=47, validation=0.936))
    loaded = load_release(path)
    assert loaded.release_metadata["epoch"] == "47"
    x = torch.randn(1, 3, 64, 64)
    with torch.no_grad():
        torch.testing.assert_close(loaded(x)[-1], model(x)[-1])
