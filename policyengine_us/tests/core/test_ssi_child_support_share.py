from pathlib import Path

from policyengine_core.parameters import load_parameter_file


def test_ssi_child_support_share_effective_date():
    # Other SSI parameters start in 1975, so test this share directly.
    name = "gov.ssa.ssi.income.exclusions.child_support_share"
    path = Path(__file__).parents[2] / "parameters" / Path(*name.split("."))
    share = load_parameter_file(str(path.with_suffix(".yaml")), name)

    # 42 USC 1382a(b)(9) excludes one dollar in three from January 1, 1974.
    assert share("1973-12-31") is None
    assert share("1974-01-01") == 1 / 3
    assert share("1974-01-02") == 1 / 3
