from policyengine_us.model_api import *


class ct_ssp_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Connecticut State Supplement to the Aged, Blind or Disabled"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_319s.htm#sec_17b-600",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
        "https://portal.ct.gov/dss/knowledge-base/articles/cash-assistance/state-supplement-cash-assistance",
    )

    def formula(person, period, parameters):
        categorically_eligible = person("ct_ssp_categorically_eligible", period)
        resource_eligible = person("ct_ssp_resource_eligible", period)
        income_eligible = person("ct_ssp_income_eligible", period)
        arrangement = person("ct_ssp_living_arrangement", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        # Earned losses can offset gross income even when the resident receives SSI.
        receives_ssi = person("ssi", period) > 0
        has_income = person("ct_ssp_gross_income", period) > 0
        return (
            categorically_eligible
            & resource_eligible
            & income_eligible
            & (~in_facility | receives_ssi | has_income)
        )
