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
        # C-131.2 lists no two-parent standard for a family of one. The parent
        # router sends only households at or above the smallest listed size
        # here; the floor keeps the table lookup defined for everyone else.
        listed_size = max_(min_(size, p.max_household_size), p.min_household_size)
        additional_people = max_(size - p.max_household_size, 0)
        monthly_standard = (
            p.amount[listed_size.astype(int)] + additional_people * p.additional_person
        )
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        # Add the five-point disregard once, as the one-parent helper does.
        return (
            monthly_standard * MONTHS_IN_YEAR / annual_fpg
            + parent.income_limit.fpl_disregard
        )
