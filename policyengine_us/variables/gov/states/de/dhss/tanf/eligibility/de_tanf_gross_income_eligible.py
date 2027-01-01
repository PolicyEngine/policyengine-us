from policyengine_us.model_api import *


class de_tanf_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF gross income eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        # Per DSSM 4008: gross income must be below 185% of the Standard of Need
        # Candidate: us-de:tanf-income-equal-to-limit
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        p = parameters(period).gov.states.de.dhss.tanf.income
        # Use the published limit where there is one.
        couple = spm_unit("de_tanf_due_month_couple", period)
        size = where(couple, 3, spm_unit("de_tanf_assistance_unit_size", period))
        published = p.gross_limit_amount.calc(size)
        gross_income_limit = where(
            published > 0, published, standard_of_need * p.gross_limit
        )

        gross_income = spm_unit("de_tanf_gross_income", period)

        # Round the gap, because amounts are stored in single precision. Some
        # limits end in half a cent, so keep three decimals.
        return np.round(gross_income_limit - gross_income, 3) > 0
