from pytest import approx

from policyengine_us import Simulation
from policyengine_us.tools.pinned_tbs import (
    get_2020_irc_tbs,
    get_pre_arpa_eitc_tbs,
)


def test_alabama_pre_arpa_eitc_and_live_system():
    # The deduction is zero either way for this couple. Inspect the credit
    # directly on the system used for Part II.
    sim = Simulation(
        situation={
            "people": {
                "head": {"age": {2021: 30}, "employment_income": {2021: 16_000}},
                "spouse": {"age": {2021: 30}},
            },
            "tax_units": {
                "couple": {"members": ["head", "spouse"], "takes_up_eitc": {2021: True}}
            },
            "households": {
                "home": {"members": ["head", "spouse"], "state_code": {2021: "AL"}}
            },
        }
    )
    live = sim.tax_benefit_system
    sim.tax_benefit_system = get_2020_irc_tbs(live)
    # Rev. Proc. 2020-45 §3.07(1): 543 - 7.65% × (16,000 - 14,820).
    assert sim.calculate("eitc", 2021)[0] == approx(452.73, abs=0.01)
    date = "2021-01-01"
    eitc = sim.tax_benefit_system.parameters.gov.irs.credits.eitc
    assert [b.amount(date) for b in eitc.max.brackets] == [543, 3_618, 5_980, 6_728]
    assert [b.amount(date) for b in eitc.phase_out.start.brackets] == [
        8_880,
        19_520,
        19_520,
        19_520,
    ]
    assert [b.amount(date) for b in eitc.phase_out.joint_bonus.brackets] == [
        5_940,
        5_950,
    ]
    assert eitc.eligibility.age.min(date) == 25
    assert eitc.phase_in_rate.brackets[0].amount(date) == 0.0765
    assert eitc.phase_out.rate.brackets[0].amount(date) == 0.0765
    assert eitc.phase_out.max_investment_income(date) == 3_650
    actual = live.parameters.gov.irs.credits.eitc
    assert actual.max.brackets[0].amount(date) == 1_502
    assert actual.phase_out.start.brackets[0].amount(date) == 11_610


def test_only_alabama_drops_the_choice_of_2019_earnings():
    # Alabama's worksheet uses "2021 information". New York keeps 2019 earnings
    # that the filer chose for the federal credit (2021 Form IT-215-I).
    live = Simulation(situation={"people": {"filer": {}}}).tax_benefit_system
    systems = (live, get_pre_arpa_eitc_tbs(live), get_2020_irc_tbs(live))
    years = {
        date: [
            system.parameters.gov.irs.credits.eitc.election_year(date)
            for system in systems
        ]
        for date in ("2020-01-01", "2021-01-01", "2022-01-01")
    }
    assert years == {
        "2020-01-01": [2019, 2019, 2019],
        "2021-01-01": [2019, 2019, 0],
        "2022-01-01": [0, 0, 0],
    }
