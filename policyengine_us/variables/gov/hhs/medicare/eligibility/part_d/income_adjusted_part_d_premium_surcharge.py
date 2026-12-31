from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.eligibility.medicare_irmaa_filing_status import (
    annual_irmaa,
)


class income_adjusted_part_d_premium_surcharge(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part D premium surcharge (income-adjusted)"
    unit = USD
    definition_period = YEAR
    defined_for = "medicare_part_d_enrolled"
    reference = "https://www.law.cornell.edu/cfr/text/42/423.286"
    documentation = "Annualized Medicare Part D IRMAA surcharge under 42 U.S.C. 1395w-113(a)(7). This is the federally set income-related premium adjustment amount, paid in addition to the beneficiary's underlying Part D plan premium. Annual bracket values come from CMS fact sheets. The brackets apply to medicare_irmaa_magi: income from two years prior, or from the benefit year when gov.simulation.medicare_irmaa_uses_current_year_income is true."

    def formula(person, period, parameters):
        scales = parameters(period).gov.hhs.medicare.part_d.irmaa
        return annual_irmaa(person, period, scales)
