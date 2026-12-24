from policyengine_us.model_api import *


class de_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.income
        # Use the published amount where there is one. Otherwise, the standard
        # is 75% of the federal poverty guideline.
        # Candidate: us-de:tanf-need-standard-rounding
        published = p.standard_of_need_amount.calc(spm_unit("spm_unit_size", period))
        calculated = spm_unit("spm_unit_fpg", period) * p.standard_of_need
        return where(published > 0, published, calculated)
