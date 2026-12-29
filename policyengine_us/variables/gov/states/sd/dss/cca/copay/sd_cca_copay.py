from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_income_eligible import (
    annual_income,
)


class sd_cca_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota CCA family co-payment"
    definition_period = MONTH
    defined_for = "sd_cca_eligible"
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=42",
        "https://dss.sd.gov/docs/childcare/assistance/Sliding_Fee_Scale.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.copay
        income_parameters = parameters(period).gov.states.sd.dss.cca.income
        adjusted, gross = annual_income(spm_unit, period, income_parameters)
        annual_fpg = spm_unit("sd_cca_fpg", period).astype(np.float64)
        # BEES 9.2. Keep annual hundredths of a cent and whole percentages
        # through the final division so only complete monthly dollars count.
        threshold = np.rint(annual_fpg * p.fpl_threshold * 10_000)
        excess = max_(adjusted - threshold, 0)
        fee = min_(excess * np.rint(p.rate * 100), adjusted * np.rint(p.max_rate * 100))
        divisor = MONTHS_IN_YEAR * 10_000 * 100
        copay = np.floor(fee / divisor)
        enrolled = spm_unit("is_sd_cca_enrolled", period)
        at_redetermination = spm_unit("sd_cca_at_redetermination", period)
        if p.phase_out_max_rate > 0:
            # State plan 3.1.1(a) limits the fee throughout graduated coverage.
            limit = np.rint(annual_fpg * income_parameters.fpl_limit * 10_000)
            phase_out = (enrolled | at_redetermination) & (adjusted > limit)
            ceiling = max_(gross, adjusted) * np.rint(p.phase_out_max_rate * 100)
            phase_out_cap = max_(np.ceil(ceiling / divisor) - 1, 0)
            copay = where(phase_out, min_(copay, phase_out_cap), copay)
        certified_copay = spm_unit("sd_cca_certified_copay", period)
        active_certification = enrolled & ~at_redetermination & (certified_copay >= 0)
        copay = where(active_certification, min_(copay, certified_copay), copay)
        # TANF enrollment waives the family co-payment. Foster and protective-
        # services waivers are child-specific: the family amount remains when
        # any ordinary eligible child is covered, and is zero only when all
        # eligible covered children qualify for a child-based waiver.
        is_tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        is_eligible_child = person("sd_cca_eligible_child", period)
        receives_child_based_waiver = person("is_in_foster_care", period) | person(
            "receives_or_needs_protective_services", period.this_year
        )
        has_waived_eligible_child = (
            spm_unit.sum(is_eligible_child & receives_child_based_waiver) > 0
        )
        has_non_waived_eligible_child = (
            spm_unit.sum(is_eligible_child & ~receives_child_based_waiver) > 0
        )
        child_based_waiver = has_waived_eligible_child & ~has_non_waived_eligible_child
        waived = is_tanf_enrolled | child_based_waiver
        return where(waived, 0, copay)
