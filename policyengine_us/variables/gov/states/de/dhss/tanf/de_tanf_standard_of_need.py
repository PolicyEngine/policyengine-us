from policyengine_us.model_api import *


class de_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=12",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.income
        unit_size = spm_unit("spm_unit_size", period)
        published_standard = p.standard_of_need_amount.calc(unit_size)
        fpg = spm_unit("spm_unit_fpg", period)
        calculated_standard = fpg * p.standard_of_need
        return where(published_standard > 0, published_standard, calculated_standard)
