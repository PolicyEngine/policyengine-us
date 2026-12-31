from policyengine_core.reforms import Reform

from policyengine_us import Simulation


class DisableParentalDeeming(Reform):
    def apply(self):
        self.neutralize_variable("ssi_unearned_income_deemed_from_ineligible_parent")


def test_nh_anb_respects_disabled_annual_deeming():
    simulation = Simulation(
        reform=DisableParentalDeeming,
        situation={
            "people": {
                "parent": {
                    "age": {2026: 38},
                    "person_id": {2026: 1},
                    "is_tax_unit_head": {2026: True},
                    "employment_income": {2026: 46_236},
                },
                "child": {
                    "age": {2026: 10},
                    "person_id": {2026: 2},
                    "parent_1_id": {2026: 1},
                    "is_tax_unit_dependent": {2026: True},
                    "is_blind": {2026: True},
                    "takes_up_ssi_if_eligible": {2026: True},
                },
            },
            "marital_units": {
                "adult": {"members": ["parent"]},
                "minor": {"members": ["child"]},
            },
            "tax_units": {"unit": {"members": ["parent", "child"]}},
            "households": {
                "home": {"members": ["parent", "child"], "state_code": {2026: "NH"}}
            },
        },
    )
    # Ordinarily the child gets ($46,236 / 12 - $20 - $65) / 2 - $994 = $890.
    # Disabled annual deeming gives $0 / 12 = $0 each month for both people.
    deemed = simulation.calculate(
        "nh_ssp_unearned_income_deemed_from_ineligible_parent", "2026-01"
    )
    assert deemed.tolist() == [0, 0]
