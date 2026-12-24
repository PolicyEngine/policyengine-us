from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    drop_cents,
)


class mi_fip_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 7-11, 22, 45
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=7",
        # PDF pages 1, 3-4
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/520.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BPB/2023-002.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(_gross_unearned_income(spm_unit, period, parameters))

    # January 2023 is the date of the bulletin that excludes direct support and
    # of the cited worksheet.
    def formula_2023(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        person = spm_unit.members
        in_group = person("mi_fip_is_in_financial_group", period)
        gross = _gross_unearned_income(spm_unit, period, parameters)
        support = max_(person("mi_fip_child_support", period), 0) * in_group
        direct = np.clip(person("mi_fip_direct_child_support", period), 0, support)
        voluntary = np.clip(
            person("mi_fip_voluntary_child_support", period), 0, support - direct
        )
        # Lines C8 and D8, then one voluntary support disregard for the group
        # on lines C10 and D10.
        countable = drop_cents(spm_unit.sum(gross - direct))
        disregard = min_(
            drop_cents(spm_unit.sum(voluntary)), p.voluntary_child_support_disregard
        )
        return max_(countable - disregard, 0)


def _gross_unearned_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.mi.mdhhs.fip.income
    person = spm_unit.members
    # The federal baseline list holds one twelfth of the year's child support.
    # Replace it with the month's amount.
    gross = (
        person("tanf_gross_unearned_income", period).astype(np.float64)
        - person("child_support_received", period)
        + person("mi_fip_child_support", period)
        - add(person, period, p.excluded_unearned_sources)
        + add(person, period, p.additional_unearned_sources)
    )
    # Excluded income can't offset other income.
    excluded = np.clip(
        person("mi_fip_excluded_unearned_income", period), 0, max_(gross, 0)
    )
    return (gross - excluded) * person("mi_fip_is_in_financial_group", period)
