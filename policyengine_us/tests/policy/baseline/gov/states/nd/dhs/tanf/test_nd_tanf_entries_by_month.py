"""North Dakota TANF entries apply only to the month and family reporting them."""

from policyengine_us import Simulation


def test_entries_stay_in_the_reported_month_and_family():
    ccap = "nd_tanf_ccap_pays_for_care"
    parent = "nd_tanf_parent_paid_for_care"
    months = "nd_tanf_disregard_months_used"
    simulation = Simulation(
        situation={
            "people": {
                "a": {"age": {2026: 35}, months: {"2026-06": 3}},
                "b": {"age": {2026: 30}},
            },
            "spm_units": {
                "first": {
                    "members": ["a"],
                    ccap: {"2026-06": "PAYS_NOTHING"},
                    parent: {"2026-06": "YES"},
                },
                "second": {"members": ["b"]},
            },
            "households": {
                "home_a": {"members": ["a"], "state_code": {2026: "ND"}},
                "home_b": {"members": ["b"], "state_code": {2026: "ND"}},
            },
        },
        default_input_period=2026,
        default_calculation_period="2026-06",
    )

    for name, entry in ((ccap, "PAYS_NOTHING"), (parent, "YES")):
        june = simulation.calculate_output(name, "2026-06")
        july = simulation.calculate_output(name, "2026-07")
        assert june.decode_to_str().tolist() == [entry, "NOT_STATED"]
        assert july.decode_to_str().tolist() == ["NOT_STATED", "NOT_STATED"]

    assert simulation.calculate_output(months, "2026-06").tolist() == [3, -1]
    assert simulation.calculate_output(months, "2026-07").tolist() == [-1, -1]
