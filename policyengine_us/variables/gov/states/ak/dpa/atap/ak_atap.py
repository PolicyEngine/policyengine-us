from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.atap.ak_atap_assistance_unit_size import (
    _unit_roles,
)


class ak_atap(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.525&secEnd=7.45.525",
        "https://www.akleg.gov/basis/statutes.asp#47.27.025",
        "https://health.alaska.gov/media/hgja52sa/alaska-tanf-state-plan-2026-2028.pdf",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.523&secEnd=7.45.523",
        "https://www.akleg.gov/pdf/billfiles/SLAs/SLA%202002/CH%2069%20SLA%202002.pdf#page=13",
    )
    defined_for = "ak_atap_eligible"

    def formula(spm_unit, period, parameters):
        # Child-only units and low-shelter-cost reductions remain unmodeled.
        p = parameters(period).gov.states.ak.dpa.atap
        need_standard = spm_unit("ak_atap_need_standard", period)
        countable_income = spm_unit("ak_atap_countable_income", period)
        maximum_payment = spm_unit("ak_atap_maximum_payment", period)
        # Preserve the historical calculation before the supported schedule.
        if hasattr(p.payment, "minimum"):
            # Recover cents from stored float32 amounts before subtracting.
            need_standard = np.round(need_standard.astype(np.float64), 2)
            countable_income = np.round(countable_income.astype(np.float64), 2)
            maximum_payment = np.round(maximum_payment.astype(np.float64), 2)

        # Per 7 AAC 45.525: Payment = (Need Standard - Countable Income)
        # multiplied by (size 2 max payment / size 2 need standard)
        # The ratio uses fixed size-2 values, not the family's actual size
        income_deficit = max_(need_standard - countable_income, 0)
        # Keep negative countable income from increasing the deficit.
        capped_deficit = min_(income_deficit, need_standard)
        size_2_max = p.payment.base
        # Per 7 AAC 45.525: ratable reduction formula always uses size-2 as base
        size_2_need = p.need_standard.amount["2"]
        if not hasattr(p.payment, "minimum"):
            return min_(capped_deficit * (size_2_max / size_2_need), maximum_payment)
        uncapped_payment = capped_deficit * size_2_max / size_2_need

        # AS 47.27.025(b) and 7 AAC 45.523(a) limit the assistance unit's payment.
        payment = min_(uncapped_payment, maximum_payment)
        if period.start.month in p.payment.summer_months:
            person = spm_unit.members
            _, parent, incapacitated, _ = _unit_roles(
                spm_unit, period, parameters, require_evidence=True
            )
            # A work-incentive entry can exclude a parent, but its default
            # cannot establish parenthood or immigration status.
            qualifying = (
                parent
                & person("is_citizen_or_legal_immigrant", period.this_year)
                & person("ak_atap_work_incentive_eligible_person", period)
            )
            two_able = (spm_unit.sum(parent) == 2) & (
                spm_unit.sum(qualifying & ~incapacitated) == 2
            )
            payment = where(two_able, payment * p.payment.summer_rate, payment)

        whole_payment = np.floor(payment)
        return where(whole_payment >= p.payment.minimum, whole_payment, 0)
