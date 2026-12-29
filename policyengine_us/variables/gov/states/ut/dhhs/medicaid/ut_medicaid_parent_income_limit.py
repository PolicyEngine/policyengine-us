from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ut_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Utah Medicaid parent income limit"
    default_value = 0
    documentation = (
        "Utah applies this parent and caretaker relative income limit as a "
        "share of the federal poverty guideline, without the five-point "
        "MAGI disregard, from 2020 onward. The variable returns zero "
        "before the dollar schedule takes effect in the annual model."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://rules.utah.gov/publicat/bulletin/2019/20190601/43706.htm",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/440-5_Calculating_Income_for_MAGI-Based_Programs.htm",
    )

    def formula(person, period, parameters):
        parent = parameters(period).gov.states.ut.dhhs.medicaid.parent
        p = parent.income_limit
        size = person("medicaid_household_size", period)
        capped_size = min_(size, p.max_household_size).astype(int)
        additional_people = max_(size - p.max_household_size, 0)
        monthly_limit = p.amount[capped_size] + additional_people * p.additional_person
        state_group = person.household("state_group_str", period)
        # Utah Medicaid Policy Manual section 440-5(C)(1)(b) excludes PCR
        # from the five-point disregard; the higher Adult Expansion limit
        # incorporates it under 42 CFR 435.603(d)(4).
        return parent.in_effect * (
            monthly_limit * MONTHS_IN_YEAR / fpg(size, state_group, period, parameters)
        )
