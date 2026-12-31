from policyengine_us.model_api import *


class dc_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Eligible for DC Temporary Assistance for Needy Families (TANF) due to income"
    )
    definition_period = MONTH
    reference = (
        "https://dcregs.dc.gov/Common/DCMR/SectionList.aspx?SectionNumber=29-5814"
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("dc_tanf_countable_income", period)
        standard_payment = spm_unit("dc_tanf_standard_payment", period)
        return countable_income <= standard_payment

    # The archived rule cites a February 22, 2008 amendment. The model
    # applies it from October 2016, when its payment schedule begins.
    def formula_2016_10_01(spm_unit, period, parameters):
        # Compare to the cent. Amounts in float32 can add up to just below the level.
        countable_income = spm_unit("dc_tanf_countable_income", period)
        standard_payment = spm_unit("dc_tanf_standard_payment", period)
        return np.round(standard_payment.astype(np.float64) - countable_income, 2) > 0
