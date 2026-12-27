"""Check amounts on the days around a change, and when a forecast takes over.

Yearly household tests read an amount once, so they miss a change that starts
a day early or late, or a yearly amount that drifts from month to month.
"""

import pytest

from policyengine_us.system import system


def _parameter(path):
    return system.parameters.get_child(path)


def _amounts_in(year, parameter):
    """``parameter`` on the first day of each month and the year's last day."""
    days = [f"{year}-{month:02}-01" for month in range(1, 13)]
    return [parameter(day) for day in [*days, f"{year}-12-31"]]


MEDICALLY_NEEDY_INCOME = (
    "gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income"
)


@pytest.mark.parametrize(
    "day, individual, couple",
    [
        # Connecticut State Plan Amendment CT-24-0006, effective March 1, 2024.
        ("2024-09-30", 723, 980),
        # CT-24-0026, effective October 1, 2024.
        ("2024-10-01", 803, 1_090),
        ("2025-02-28", 803, 1_090),
        # CT-25-0013, effective March 1, 2025.
        ("2025-03-01", 835, 1_128),
    ],
)
def test_connecticut_medically_needy_limits_change_on_their_dates(
    day, individual, couple
):
    assert _parameter(f"{MEDICALLY_NEEDY_INCOME}.individual.CT")(day) == individual
    assert _parameter(f"{MEDICALLY_NEEDY_INCOME}.couple.CT")(day) == couple


def test_spm_work_expense_changes_each_january():
    amount = _parameter("gov.census.spm.work_expense.weekly_amount")
    cpi_u = _parameter("gov.bls.cpi.cpi_u")
    # Census P60-290, endnote 24: $42.00 median x 85% for all of 2025.
    assert _amounts_in(2025, amount) == pytest.approx([35.70] * 13)
    for year in (2026, 2027):
        growth = cpi_u(f"{year - 1}-12-01") / cpi_u(f"{year - 2}-12-01")
        forecast = amount(f"{year - 1}-12-31") * growth
        assert _amounts_in(year, amount) == pytest.approx([forecast] * 13)


def test_missouri_public_pension_cap_follows_cpi_u_after_2026():
    maximum = _parameter(
        "gov.states.mo.tax.income.deductions.social_security_and_public_pension"
        ".mo_max_social_security_benefit"
    )
    index = _parameter("gov.hhs.fpg_uprating")
    # Missouri Department of Revenue pension FAQs.
    assert _amounts_in(2026, maximum) == [48_967] * 13
    forecast = 48_967 * index("2027-01-01") / index("2026-01-01")
    assert _amounts_in(2027, maximum) == pytest.approx([forecast] * 13)
