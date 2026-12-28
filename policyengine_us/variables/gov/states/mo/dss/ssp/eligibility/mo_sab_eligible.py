from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.ssp.eligibility.mo_ssp_resource_eligible import (
    meets_mo_ssp_resource_limit,
)
from policyengine_us.variables.gov.states.mo.dss.ssp.mo_ssp_living_arrangement import (
    MOSSPLivingArrangement,
)


class mo_sab_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Missouri Supplemental Aid to the Blind"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.030",
        "https://revisor.mo.gov/main/OneSection.aspx?section=209.030",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0410-000-00/0410-020-00/",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0415-000-00/0415-005-00/0415-005-05/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dss.ssp
        age = person("age", period.this_year)
        is_blind = person("is_blind", period.this_year)
        living_arrangement = person("mo_ssp_living_arrangement", period)
        has_eligible_arrangement = living_arrangement != MOSSPLivingArrangement.NONE
        countable_income = person("mo_sab_countable_income", period)
        meets_need = countable_income < p.sab.consolidated_standard
        limit = p.eligibility.resource_limit.sab
        meets_resources = meets_mo_ssp_resource_limit(
            person, period, limit.individual, limit.couple
        )
        meets_immigration = person(
            "mo_ssp_immigration_status_eligible", period.this_year
        )
        return (
            has_eligible_arrangement
            & is_blind
            & (age >= p.age_threshold.sab)
            & meets_need
            & meets_resources
            & meets_immigration
        )
