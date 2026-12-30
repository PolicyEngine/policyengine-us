from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_child_support_income import (
    allocate_support,
)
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
        # PDF pages 1-4
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/504.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(_gross_unearned_income(spm_unit, period, parameters))

    # January 2023 is the date of the bulletin that excludes direct support and
    # of the cited worksheet.
    def formula_2023(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        person = spm_unit.members
        in_group = person("mi_fip_is_in_financial_group", period)
        support = max_(person("mi_fip_child_support", period), 0)
        direct = np.clip(person("mi_fip_direct_child_support", period), 0, support)
        voluntary = np.clip(
            person("mi_fip_voluntary_child_support", period), 0, support - direct
        )
        # Move mixed support only when all receipts are for children in the
        # financial group. Use the same decision for the total and both parts.
        mixed = (
            np.count_nonzero(
                [direct > 0, voluntary > 0, support - direct - voluntary > 0], axis=0
            )
            > 1
        )
        gross = _gross_unearned_income(spm_unit, period, parameters, mixed)
        holder = _excluded_for_ssi(person, period, in_group)
        direct = (
            allocate_support(person, period, direct, holder, mixed, in_group) * in_group
        )
        voluntary = (
            allocate_support(person, period, voluntary, holder, mixed, in_group)
            * in_group
        )
        # Lines C8 and D8, then one voluntary support disregard for the group
        # on lines C10 and D10.
        countable = drop_cents(spm_unit.sum(gross - direct))
        disregard = min_(
            drop_cents(spm_unit.sum(voluntary)), p.voluntary_child_support_disregard
        )
        return max_(countable - disregard, 0)


def _excluded_for_ssi(person, period, in_group):
    return ~in_group & ((person("ssi", period) > 0) | person("receives_ssi", period))


def _gross_unearned_income(spm_unit, period, parameters, mixed=None):
    p = parameters(period).gov.states.mi.mdhhs.fip.income
    person = spm_unit.members

    def sources(names, count):
        total = np.zeros(person.count)
        for name in names:
            total += count(person(name, period).astype(np.float64))
        return total

    def as_is(amount):
        return amount

    def at_least_zero(amount):
        return max_(amount, 0)

    # The federal baseline total holds one twelfth of the year's child support.
    # Replace it with the month's amount.
    baseline_sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    replaced = ["child_support_received", *p.excluded_unearned_sources]
    kept = [source for source in baseline_sources if source not in replaced]
    baseline = person("tanf_gross_unearned_income", period).astype(np.float64)
    baseline -= sources(replaced, as_is)
    # A loss in one source, such as a rental, doesn't lower the others (BEM 504).
    # A total that isn't the sum of its sources was entered, so it stands.
    is_calculated = np.abs(baseline - sources(kept, as_is)) < 0.01
    in_group = person("mi_fip_is_in_financial_group", period)
    support = sources(["mi_fip_child_support"], at_least_zero)
    gross = (
        where(is_calculated, sources(kept, at_least_zero), baseline)
        + allocate_support(
            person,
            period,
            support,
            _excluded_for_ssi(person, period, in_group),
            mixed,
            in_group,
        )
        + sources(p.additional_unearned_sources, at_least_zero)
    )
    # Excluded income can't offset other income.
    excluded = np.clip(
        person("mi_fip_excluded_unearned_income", period), 0, max_(gross, 0)
    )
    return (gross - excluded) * in_group
