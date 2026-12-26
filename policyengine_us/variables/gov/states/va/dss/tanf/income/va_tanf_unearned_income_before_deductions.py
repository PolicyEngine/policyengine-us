from policyengine_us.model_api import *


def _replace_annual_child_support(spm_unit, period, unearned):
    annual_support_share = add(spm_unit, period, ["child_support_received"])
    monthly_support = max_(spm_unit("va_tanf_child_support_received", period), 0)
    return unearned + (monthly_support - annual_support_share)


class va_tanf_unearned_income_before_deductions(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia TANF unearned income before disregards"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31"

    def formula(spm_unit, period, parameters):
        # Use the earliest shared income categories for historical Virginia income.
        sources = parameters.gov.hhs.tanf.cash.income.sources.unearned("2010-07-01")
        unearned = add(spm_unit, period, sources)
        return _replace_annual_child_support(spm_unit, period, unearned)

    def formula_2010_07(spm_unit, period, parameters):
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        return _replace_annual_child_support(spm_unit, period, unearned)
