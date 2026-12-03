from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.ssp.mo_ssp_living_arrangement import (
    MOSSPLivingArrangement,
)


class mo_snc_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Missouri Supplemental Nursing Care"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.030",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0605-000-00/0605-005-00/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-025-00/",
    )

    def formula(person, period, parameters):
        living_arrangement = person("mo_ssp_living_arrangement", period)
        categories = MOSSPLivingArrangement
        in_facility = (living_arrangement != categories.SAB) & (
            living_arrangement != categories.NONE
        )
        in_category = person("mo_ssp_category_eligible", period)
        meets_age = person("mo_ssp_age_eligible", period)
        meets_resources = person("mo_ssp_resource_eligible", period)
        meets_immigration = person(
            "mo_ssp_immigration_status_eligible", period.this_year
        )
        countable_income = person("mo_snc_countable_income", period)
        facility_base_charge = person("mo_snc_facility_base_charge", period)
        return (
            in_facility
            & in_category
            & meets_age
            & meets_resources
            & meets_immigration
            & (countable_income < facility_base_charge)
        )
