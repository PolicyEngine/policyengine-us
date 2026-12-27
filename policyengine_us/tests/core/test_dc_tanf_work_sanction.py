import pytest

from policyengine_us.system import system as SYSTEM


@pytest.mark.parametrize(
    "month, rate", [("2026-10", 0.06), ("2027-09", 0.06), ("2027-10", 0.25)]
)
def test_dc_tanf_work_sanction_rate_parameter_schedule(month, rate):
    # Keep the ongoing sanction behavior in YAML, but pin the 2027-10 rate step
    # here until the YAML runner can safely cover this future monthly period.
    assert (
        SYSTEM.parameters(month).gov.states.dc.dhs.tanf.work_requirement.sanction.rate
    ) == pytest.approx(rate)
