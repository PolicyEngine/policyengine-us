from policyengine_us.model_api import *


class wa_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington TANF resources eligible"
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0005"
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        # The limit is read for the year. A change within a year counts from the next.
        p = parameters(period.this_year).gov.states.wa.dshs.tanf
        countable_resources = spm_unit("wa_tanf_countable_resources", period)
        return countable_resources <= p.resource_limit
