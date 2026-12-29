from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import round_or_tanf_amount


class or_tanf_calculated_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF grant before the minimum and eligibility"
    documentation = (
        "The payment standard minus adjusted income, rounded down to a whole "
        "dollar. A need group member outside the benefit group counts only the "
        "benefit group's share of the need group."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
        # PDF pages 1-3
        "https://ch461rules.odhs.oregon.gov/historical/461-160-0100_history.pdf#page=1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0060",
        "https://records.sos.state.or.us/ORSOSCMSearch/Search/DocumentStream.ashx?uri=4800567#page=26",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        payment_standard = spm_unit("or_tanf_payment_standard", period)
        adjusted_income = spm_unit("or_tanf_adjusted_income", period)
        prorated_member = person("or_tanf_need_group_member", period) & ~person(
            "or_tanf_benefit_group_member", period
        )
        prorated_income = spm_unit.sum(
            person("or_tanf_adjusted_income_person", period) * prorated_member
        )
        need_size = spm_unit("or_tanf_need_group_size", period)
        benefit_size = spm_unit("or_tanf_benefit_group_size", period)
        uncounted_share = 1 - benefit_size / max_(need_size, 1)
        counted_income = max_(adjusted_income - prorated_income * uncounted_share, 0)
        grant = round_or_tanf_amount(payment_standard - counted_income)
        return np.floor(max_(grant, 0))
