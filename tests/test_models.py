import pytest
import torch

from scope_polyp.models import build_model
from scope_polyp.models.heads import ResidualSemanticHead


@pytest.mark.parametrize("name, head_params", [("pvt-pranet", 97), ("scope", 5_985)])
def test_forward_shapes_and_head_size(name, head_params):
    torch.manual_seed(0)
    model = build_model(name).eval()
    with torch.no_grad():
        outputs = model(torch.randn(1, 3, 64, 96))
    assert len(outputs) == 4
    assert all(o.shape == (1, 1, 64, 96) for o in outputs)
    assert sum(p.numel() for p in model.head.parameters()) == head_params


def test_parameter_counts():
    # Release layout: dead research tensors removed (see docs/REPRODUCIBILITY.md).
    assert sum(p.numel() for p in build_model("pvt-pranet").parameters()) == 33_120_615
    assert sum(p.numel() for p in build_model("scope").parameters()) == 33_126_503


def test_rsh_fold_is_exact():
    torch.manual_seed(0)
    head = ResidualSemanticHead(96, 32)
    for m in head.modules():
        if isinstance(m, torch.nn.BatchNorm2d):
            m.running_mean.uniform_(-1, 1)
            m.running_var.uniform_(0.5, 2)
            m.weight.data.uniform_(0.5, 1.5)
            m.bias.data.uniform_(-0.5, 0.5)
    head.eval()
    folded = head.fold()
    s = torch.randn(2, 96, 11, 13)
    with torch.no_grad():
        torch.testing.assert_close(folded(s), head(s), rtol=1e-5, atol=1e-5)
    assert sum(p.numel() for p in folded.parameters()) == 4_609


def test_fold_requires_eval():
    with pytest.raises(RuntimeError):
        ResidualSemanticHead().train().fold()


def test_rsh_zero_half_receives_no_signal():
    head = ResidualSemanticHead()
    s = torch.randn(2, 96, 8, 8)
    head(s).sum().backward()
    # Depthwise filters of the zero channels see only zeros.
    assert torch.count_nonzero(head.block[0][0].weight.grad[32:]) == 0
