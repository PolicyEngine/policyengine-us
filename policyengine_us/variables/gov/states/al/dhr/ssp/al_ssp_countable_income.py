from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.al.dhr.ssp._al_ssp_award import (
    _income_cents,
    _in_kind_support,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class al_ssp_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Alabama SSP non-SSI monthly countable income"
    documentation = (
        "If income changes during the year, enter each month's countable "
        "income here after exclusions. Otherwise the calculation spreads "
        "annual earnings and unearned income evenly across the year."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "al_ssp_non_ssi"
    reference = (
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=106",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-3-Public-Assistance-Payment-Manual.pdf#page=2",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-3-Public-Assistance-Payment-Manual.pdf#page=7",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1147.pdf#page=1",
    )

    def formula(person, period, parameters):
        spouse_index = _ssi_spouse_index(person, period)
        spouse = np.maximum(spouse_index, 0)
        couple = person("al_ssp_non_ssi_couple", period)
        earned, unearned = _income_cents(person, period, parameters)
        earned /= 100 * MONTHS_IN_YEAR
        unearned /= 100 * MONTHS_IN_YEAR
        needs_based = min_(
            max_(person("al_ssp_needs_based_income", period), 0), unearned
        )
        other_unearned = unearned - needs_based
        in_kind = _in_kind_support(person, period, parameters)

        # Apply one set of exclusions to the budget unit's income.
        unit_earned = earned + where(couple, earned[spouse], 0)
        unit_unearned = other_unearned + where(couple, other_unearned[spouse], 0)
        # 20 CFR 416.1147(c) gives a couple one in-kind value. SSI's variable
        # holds that whole value for each spouse, so count the larger one once.
        unit_unearned = unit_unearned + where(
            couple, max_(in_kind, in_kind[spouse]), in_kind
        )
        unit_needs_based = needs_based + where(couple, needs_based[spouse], 0)

        # With an ineligible spouse, deduct child allocations before the
        # earned exclusion, half the individual FBR, and the care standard.
        child_allocation = person("ssi_spousal_deeming_child_allocations", period)
        spouse_unearned = max_(other_unearned[spouse] - child_allocation, 0)
        unused_allocation = max_(child_allocation - other_unearned[spouse], 0)
        spouse_earned = _apply_ssi_exclusions_monthly(
            earned[spouse] - unused_allocation,
            0,
            parameters,
            period,
            general_exclusion=0,
        )
        p = parameters(period).gov
        category = person("al_ssp_payment_category", period)
        care_standard = p.states.al.dhr.ssp.amount[category]
        half_fbr = ssi_living_arrangement_amount(
            person, period, parameters, p.ssa.ssi.amount.individual / 2
        )
        deemed = max_(spouse_unearned + spouse_earned - half_fbr - care_standard, 0)
        unit_unearned += where((spouse_index >= 0) & ~couple, deemed, 0)
        return unit_needs_based + _apply_ssi_exclusions_monthly(
            unit_earned, unit_unearned, parameters, period
        )
