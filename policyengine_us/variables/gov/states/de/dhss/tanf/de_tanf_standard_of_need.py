from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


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
        couple = spm_unit("de_tanf_due_month_couple", period)
        size = where(couple, 3, spm_unit("spm_unit_size", period))
        published = p.standard_of_need_amount.calc(size)
        guideline = spm_unit("spm_unit_fpg", period)
        if np.any(couple):
            # DSSM 4010 screens the family at its size after birth.
            group = spm_unit.household("state_group_str", period.this_year)
            three = fpg(3, group, period.this_year, parameters) / MONTHS_IN_YEAR
            guideline = where(couple, three, guideline)
        calculated = guideline * p.standard_of_need
        return where(published > 0, published, calculated)
