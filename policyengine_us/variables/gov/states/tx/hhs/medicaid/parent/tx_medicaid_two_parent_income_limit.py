from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class tx_medicaid_two_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid two-parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-130-medical-programs",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
    )

    def formula(person, period, parameters):
        parent = parameters(period).gov.states.tx.hhs.medicaid.parent
        p = parent.two_parent_income_limit
        size = person("medicaid_household_size", period)
        # C-131.2 shows N/A for a two-parent household of one, so there is no
        # standard below the smallest listed size and the helper returns zero.
        # The floor only keeps the table lookup defined for those households;
        # the parent router never sends them here.
        listed = size >= p.min_household_size
        lookup_size = max_(min_(size, p.max_household_size), p.min_household_size)
        additional_people = max_(size - p.max_household_size, 0)
        monthly_standard = (
            p.amount[lookup_size.astype(int)] + additional_people * p.additional_person
        )
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        # Add the five-point disregard once, as the one-parent helper does.
        listed_limit = (
            monthly_standard * MONTHS_IN_YEAR / annual_fpg
            + parent.income_limit.fpl_disregard
        )
        return where(listed, listed_limit, 0)
