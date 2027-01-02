from policyengine_us import Simulation


def test_january_enrollment_set_after_construction():
    members = ["parent", "child"]
    simulation = Simulation(
        default_input_period="2027",
        situation={
            "people": {
                "parent": {"age": 40, "employment_income": 42_000},
                "child": {
                    "age": 4,
                    "childcare_attending_days_per_month": 20,
                    "ok_ccs_star_level": "STAR_5",
                },
            },
            "spm_units": {
                "family": {
                    "members": members,
                    "ok_ccs_activity_eligible": True,
                    "spm_unit_pre_subsidy_childcare_expenses": 24_000,
                }
            },
            "households": {"home": {"members": members, "state_code": "OK"}},
        },
    )
    simulation.set_input("ok_ccs_enrolled", "2027-01", [True])
    # $42,000 / 12 = $3,500 qualifies at renewal. Appendices C-4 and
    # C-4-B give 12 * (20 * $41.30 - $223) = $7,236.
    assert round(float(simulation.calculate("ok_ccs", "2027")[0]), 2) == 7_236.0000
