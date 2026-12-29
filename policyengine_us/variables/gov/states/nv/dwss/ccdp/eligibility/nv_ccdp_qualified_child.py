from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_activity_eligible import (
    nv_ccdp_child_activity,
)


class nv_ccdp_qualified_child(Variable):
    value_type = bool
    entity = Person
    label = "Child who meets Nevada CCDP child, income, and activity rules"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=43"

    def formula_2024_07_01(person, period, parameters):
        in_placement = person("nv_ccdp_protective_care_group", period) > 0
        ordinary_income = person.spm_unit("nv_ccdp_income_eligible", period)
        placement_income = person("nv_ccdp_protective_care_income_eligible", period)
        income_eligible = where(in_placement, placement_income, ordinary_income)
        spm_unit = person.spm_unit.reference_entity
        return (
            nv_ccdp_child_in_month(person, period, parameters)
            & income_eligible
            & nv_ccdp_child_activity(spm_unit, period, parameters)
        )
