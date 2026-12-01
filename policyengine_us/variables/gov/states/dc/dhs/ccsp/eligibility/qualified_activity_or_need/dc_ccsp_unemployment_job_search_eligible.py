from policyengine_us.model_api import *


class dc_ccsp_unemployment_job_search_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Caregiver qualifies for DC child care job search through unemployment insurance"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=9"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp.eligibility
        return (
            p.unemployment_compensation_qualifies
            & person("is_tax_unit_head_or_spouse", period)
            & person("dc_ccsp_receives_unemployment_insurance", period)
        )
