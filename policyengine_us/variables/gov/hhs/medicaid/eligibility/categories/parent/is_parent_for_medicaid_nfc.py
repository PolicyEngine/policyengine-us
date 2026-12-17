from policyengine_us.model_api import *


class is_parent_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent non-financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        state = person.household("state_code_str", period)
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        requires_deprivation = p.requires_deprivation[state].astype(bool)
        is_single_parent = person("is_single_parent_household", period)
        # Georgia's plan also counts a two-parent family as deprived through a
        # parent's unemployment or incapacity.
        has_deprived_child = is_single_parent | person.tax_unit(
            "ga_medicaid_two_parent_deprivation", period
        )
        return is_caretaker & (~requires_deprivation | has_deprived_child)
