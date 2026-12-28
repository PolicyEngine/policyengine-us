from policyengine_us.model_api import *


class is_snap_gross_test_full_income_count_alien(Variable):
    value_type = bool
    entity = Person
    label = (
        "SNAP ineligible alien with fully counted income under the gross income test"
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(3)(i)"

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.income.ineligible_members
        state = person.household("state_code_str", period)
        discretion_alien = person("is_snap_state_discretion_ineligible_alien", period)
        hybrid_state = np.isin(state, p.gross_test_full_count_states)
        # Some states' gross test full counts reach undocumented members only.
        status = person("immigration_status", period.this_year).decode_to_str()
        undocumented_alien = discretion_alien & (status == "UNDOCUMENTED")
        undocumented_only_hybrid_state = np.isin(
            state, p.gross_test_full_count_undocumented_only_states
        )
        return (discretion_alien & hybrid_state) | (
            undocumented_alien & undocumented_only_hybrid_state
        )
