import numpy as np
import pytest

from policyengine_us import Simulation

CYCLE = "de_tanf_earned_income_disregard_month"


def situation(*wages):
    data = {"people": {}, "spm_units": {}, "households": {}}
    for i, wage in enumerate(wages):
        parent, child = f"parent_{i}", f"child_{i}"
        data["people"][parent] = {
            "age": {2025: 35, 2026: 36},
            "employment_income_before_lsr": {2026: 12 * wage},
        }
        data["people"][child] = {"age": {2025: 9, 2026: 10}}
        data["spm_units"][f"family_{i}"] = {
            "members": [parent, child],
            "receives_tanf": {2026: True},
        }
        data["households"][f"home_{i}"] = {
            "members": [parent, child],
            "state_code": {2025: "DE", 2026: "DE"},
        }
    return data


# DSSM 4004.2 and 4008. Need for two is $1,352.50 through September
# 2026 and $1,353 from October. Drop cents from half the gap. Count
# 2/3 of wages over $120 for four months, then all wages over $120
# for eight months. From month 13 only the $90 work expense remains.
@pytest.mark.parametrize(
    "wage, updates, expected",
    [
        # $866 then $1,299 countable. 4 x $243 + 5 x $26 + 3 x $27.
        (1_419, [("2026-08", 8)], 1_183),
        # $868 then $1,302 countable. 4 x $242 + 8 x $25.
        (1_422, [("2026-02", 2), ("2026-03", 3)], 1_168),
        # $840 then $1,260 countable. 4 x $256 + 8 x $46.
        (1_380, [("2026-02", 2)], 1_392),
    ],
)
def test_annual_value_returning_after_update_does_not_restart_cycle(
    wage, updates, expected
):
    simulation = Simulation(situation=situation(wage))
    simulation.set_input(CYCLE, "2026", np.array([1, 0]))
    for period, month in updates:
        simulation.set_input(CYCLE, period, np.array([month, 0]))
    assert simulation.calculate("de_tanf", 2026).tolist() == [expected]


def test_december_start_does_not_restart_in_january():
    data = situation(1_380)
    data["people"]["parent_0"]["employment_income_before_lsr"][2025] = 12 * 1_380
    data["spm_units"]["family_0"]["receives_tanf"]["2025-12"] = True
    simulation = Simulation(situation=data)
    simulation.set_input(CYCLE, "year:2025-12:1", np.array([1, 0]))
    # Month 13 in December 2026 leaves $1,290 countable.
    # January to December pays 3 x $256 + 8 x $46 + $31.
    assert simulation.calculate("de_tanf", 2026).tolist() == [1_167]


def test_february_update_does_not_restart_either_family():
    simulation = Simulation(situation=situation(1_380, 1_380))
    simulation.set_input(CYCLE, "2026", np.array([1, 0, 1, 0]))
    simulation.set_input(CYCLE, "2026-02", np.array([2, 0, 0, 0]))
    # The second worker has no update. Each gets 4 x $256 + 8 x $46.
    assert simulation.calculate("de_tanf", 2026).tolist() == [1_392, 1_392]


def enrollment_situation(wage, *entries):
    data = situation(*([wage] * len(entries)))
    for family, entry in zip(data["spm_units"].values(), entries):
        del family["receives_tanf"]
        family["is_tanf_enrolled"] = entry
    return data


@pytest.mark.parametrize(
    "wage, initial, months, expected",
    [
        # DSSM 4008. Applicant income $420 - $90 = $330 exceeds both caps.
        (420, True, 12, 0),
        # $200 then $300 countable pays both caps: 9 x $270 + 3 x $324.
        (420, False, 12, 3_402),
        # DSSM 4004.2 and 4008. January and the next four months qualify.
        # ($1,210 - $120) x 2/3 leaves a capped grant, so 5 x $270.
        (1_210, False, 1, 1_350),
        # January fails at $1,120. Then 4 x $270 + 7 x $131 on $1,090
        # countable after the first four months.
        (1_210, True, 1, 1_997),
    ],
)
def test_enrollment_updated_after_setup(wage, initial, months, expected):
    simulation = Simulation(situation=enrollment_situation(wage, {2026: initial}))
    for month in range(1, months + 1):
        simulation.set_input(
            "is_tanf_enrolled", f"2026-{month:02}", np.array([not initial])
        )
    assert simulation.calculate("de_tanf", 2026).tolist() == [expected]


def test_enrollment_updated_for_two_families():
    data = enrollment_situation(1_210, {"2026-01": False}, {"2026-01": True})
    simulation = Simulation(situation=data)
    simulation.set_input("is_tanf_enrolled", "2026-01", np.array([True, False]))
    # January receipt pays 5 x $270. Without it $1,120 exceeds both caps.
    assert simulation.calculate("de_tanf", 2026).tolist() == [1_350, 0]


def test_enrollment_axis():
    data = enrollment_situation(1_210, {"2026-01": False})
    data["axes"] = [
        [
            {
                "name": "is_tanf_enrolled",
                "period": "2026-01",
                "min": 0,
                "max": 1,
                "count": 2,
            }
        ]
    ]
    simulation = Simulation(situation=data)
    # $1,120 exceeds both applicant caps. January receipt pays 5 x $270.
    assert simulation.calculate("de_tanf", 2026).tolist() == [0, 1_350]
