from policyengine_us.model_api import *


class fl_medicaid_family_medically_needy_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Florida family-related Medicaid medically needy income level"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.myflfamilies.com/documents/30446.pdf#page=1",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=35",
    )

    def formula(person, period, parameters):
        # Appendix A-7 defines the family MNIL as the parent standard
        # including the standard disregard, effective January 2014.
        p = parameters(period).gov.states.fl.dcf.medicaid.parent.income_limit
        size = person("medicaid_household_size", period.this_year)
        listed_size = min_(size, p.max_household_size).astype(int)
        additional = max_(size - p.max_household_size, 0)
        return p.amount[listed_size] + additional * p.additional_person
