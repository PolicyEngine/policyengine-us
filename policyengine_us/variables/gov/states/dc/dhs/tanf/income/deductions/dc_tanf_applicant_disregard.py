from policyengine_us.model_api import *


class dc_tanf_applicant_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC TANF wage disregard in an applicant's grant beside a deemed parent"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(a)(4A)",
        "https://dhs.dc.gov/sites/default/files/2026-09/DC%20TANF%20State%20Plan_October%202026_Final.pdf#page=22",
    )

    def formula_2016_10_01(spm_unit, period, parameters):
        # Two thirds of the wages come off for every family's grant, but not for an
        # applicant's eligibility. The model leaves them out for applicants and takes
        # them off here only as far as a known SSI parent's income lowers the grant.
        p = parameters(period).gov.states.dc.dhs.tanf.income.deductions
        earned = spm_unit("dc_tanf_countable_earned_income", period)
        care = spm_unit("dc_tanf_childcare_deduction", period)
        left = earned * (1 - p.earned_income_disregard.percentage)
        disregard = max_(earned - care, 0) - max_(left - care, 0)
        deemed = add(spm_unit, period, ["dc_tanf_deemed_parent_income"])
        return where(spm_unit("is_tanf_enrolled", period), 0, min_(disregard, deemed))
