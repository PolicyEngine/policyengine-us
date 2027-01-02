from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility._determination import (
    family_size,
)
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


def _scheduled_copay(spm_unit, period, parameters):
    p = parameters(period).gov.states.ok.dhs.ccs.copay
    # Use the size-ten column for larger households (Appendix C-4).
    income = spm_unit("ok_ccs_countable_income", period)
    size = family_size(spm_unit, period, parameters)
    copay = select(
        [size == n for n in range(1, 10)],
        [getattr(p.amount, f"size_{n}").calc(income) for n in range(1, 10)],
        default=p.amount.size_10.calc(income),
    )
    # Predetermined eligible households and income-exempt foster, adopted-from-
    # foster, and nonparent-caretaker households pay nothing (OAC 340:40-7-1,
    # 340:40-7-6(b), 340:40-7-12(6)).
    predetermined = spm_unit("ok_ccs_predetermined_eligible", period)
    person = spm_unit.members
    eligible_child = person("ok_ccs_eligible_child", period)
    exemption = person("ok_ccs_financial_exemption", period)
    exemption_type = exemption.possible_values
    exempt_child = eligible_child & (
        person("is_in_foster_care", period)
        | (exemption == exemption_type.ADOPTED_FROM_FOSTER_CARE)
        | (exemption == exemption_type.NONPARENT_CARETAKER)
    )
    all_children_exempt = spm_unit.any(eligible_child) & ~spm_unit.any(
        eligible_child & ~exempt_child
    )
    return where(predetermined | all_children_exempt, 0, copay)


class ok_ccs_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Oklahoma Child Care Subsidy family share copayment"
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        # PDF pages 1-2
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4.pdf#page=1",
        "https://okrules.elaws.us/oac/340:40-5-1",
    )

    def formula(spm_unit, period, parameters):
        current = _scheduled_copay(spm_unit, period, parameters)
        # A decrease takes effect immediately. Only renewal can raise the
        # approved amount. Eligibility still tests current income for closure.
        approved = current
        for month, assets in certifications(spm_unit, period):
            scheduled = _scheduled_copay(spm_unit, month, parameters)
            approved = where(assets >= 0, scheduled, approved)
        return min_(current, approved)
