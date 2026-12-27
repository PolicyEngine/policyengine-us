from policyengine_us.model_api import *


class is_parent_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent non-financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-R-37-82-701",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        state = person.household("state_code_str", period)
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        requires_deprivation = p.requires_deprivation[state].astype(bool)
        is_single_parent = person("is_single_parent_household", period)
        qualifies = is_caretaker & (~requires_deprivation | is_single_parent)
        # Annual parameters use January 1, so Hawaii's November 10, 2016
        # amendment first affects the 2017 calculation.
        needs_enrollment = (state == "HI") & p.dependent_child.hi_requires_enrollment
        needs_eligibility = state == "MT"
        restricted = needs_enrollment | needs_eligibility
        if not (qualifies & restricted).any():
            return qualifies

        # Both coverage variables evaluate the parent group for everyone.
        # Hold this test fixed in a private branch. A dependent cannot be
        # the caretaker filer, so its own Medicaid result is unchanged.
        simulation = person.simulation
        name = f"{simulation.branch_name}_medicaid_parent_child_{period}"
        with temporary_override_branch(
            simulation, name, period, {"is_parent_for_medicaid_nfc": qualifies}
        ) as branch:
            child_person = branch.populations["person"]
            eligible = child_person("is_medicaid_eligible", period)
            if needs_enrollment.any():
                enrolled = child_person("medicaid_enrolled", period)
                eligible = where(needs_enrollment, enrolled, eligible)

        # The same child must meet both the relationship and coverage tests.
        child = person("is_medicaid_dependent_child", period)
        has_qualifying_child = person.tax_unit.any(child & eligible)
        return qualifies & (~restricted | has_qualifying_child)
