from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class nc_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/ma-3321.pdf#page=1",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.medicaid.parent.income_limit
        disregard = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.parent.fpl_disregard
        size = person("medicaid_household_size", period)
        capped_size = min_(size, p.max_household_size).astype(int)
        additional_people = max_(size - p.max_household_size, 0)
        monthly_limit = p.amount[capped_size] + additional_people * p.additional_person
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        # The MAF-C/N standard excludes the 5% FPL disregard, which MA-3321
        # lists in its own row; add it as a share of the guideline.
        return monthly_limit * MONTHS_IN_YEAR / annual_fpg + disregard
