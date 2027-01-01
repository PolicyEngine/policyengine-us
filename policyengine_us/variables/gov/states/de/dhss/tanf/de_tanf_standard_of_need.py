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
        # DSSM 4010 screens the family at its size after birth.
        couple = spm_unit("de_tanf_due_month_couple", period)
        size = where(couple, 3, spm_unit("de_tanf_assistance_unit_size", period))
        published = p.standard_of_need_amount.calc(size)
        # The family's guideline applies unless the unit leaves somebody out
        # or the unborn child counts.
        year = period.this_year
        state_group = spm_unit.household("state_group_str", year)
        guideline = where(
            size == spm_unit("spm_unit_size", year),
            spm_unit("spm_unit_fpg", period),
            fpg(size, state_group, year, parameters) / MONTHS_IN_YEAR,
        )
        calculated = guideline * p.standard_of_need
        # A unit without members has no need.
        return where(size > 0, where(published > 0, published, calculated), 0)
