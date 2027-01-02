import pytest
from policyengine_us import Simulation


@pytest.mark.parametrize(
    "enrolled",
    [[True], [False], [True, False], [False, True]],
    ids=["January recipient", "applicant", "recipient first", "applicant first"],
)
def test_parent_earning_1400_with_seven_year_old(enrolled):
    situation = {"people": {}, "spm_units": {}, "households": {}}
    for i in range(len(enrolled)):
        parent, child = f"parent{i}", f"child{i}"
        situation["people"][parent] = {
            "age": {"2026": 30},
            "employment_income_before_lsr": {"2026": 16_800},
        }
        situation["people"][child] = {"age": {"2026": 7}}
        situation["spm_units"][f"unit{i}"] = {"members": [parent, child]}
        situation["households"][f"home{i}"] = {
            "members": [parent, child],
            "state_code": {"2026": "NH"},
        }
    simulation = Simulation(situation=situation)
    simulation.set_input("is_tanf_enrolled", "2026-01", enrolled)
    # He-W 654.13(b)-(e): January counts through July. Recipients get
    # 1,082 - 1,400 * 0.5 = 382. Applicants fail at 1,400 * 0.8 = 1,120.
    assert simulation.calculate("nh_fanf", "2026-07").tolist() == [
        382 if received else 0 for received in enrolled
    ]
    assert simulation.calculate("nh_fanf", "2026-08").tolist() == [0] * len(enrolled)
