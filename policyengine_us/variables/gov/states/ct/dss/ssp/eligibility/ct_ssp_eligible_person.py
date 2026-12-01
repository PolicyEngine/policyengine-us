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
        # A person who qualifies for SSI and has no other income receives
        # a supplement only if they take up SSI.
        has_income_to_supplement = person("ct_ssp_gross_income", period) > 0
        return (
            categorically_eligible
            & resource_eligible
            & income_eligible
            & has_income_to_supplement
        )
