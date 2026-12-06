from policyengine_us.model_api import *


class de_tanf_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF gross income eligible"
    definition_period = MONTH
    reference = (
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=12",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.income
        unit_size = spm_unit("spm_unit_size", period)
        published_limit = p.gross_limit_amount.calc(unit_size)
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        gross_income_limit = where(
            published_limit > 0, published_limit, standard_of_need * p.gross_limit
        )

        gross_income = spm_unit("de_tanf_gross_income", period)

        return gross_income <= gross_income_limit
