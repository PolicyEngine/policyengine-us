from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counted_farm_profit import (
    qualifying_farm_loss,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income_person import (
    FARM_PROFIT,
    counted_earned_sources,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    round_snap_amount,
    snap_rounding,
)


def counted_earned_income(spm_unit, period, parameters, share, rounding):
    """Monthly earned income at each member's counted `share`."""
    person = spm_unit.members
    person_total = person("snap_earned_income_person", period)
    sources = counted_earned_sources(person, period, parameters)
    # A total that was entered directly keeps its amount, so only an exact match
    # with the sum of the sources is the model's own calculation. To the cent, an
    # entered $1,000 would match sources of $500 and $499.996, which drop to $999.
    total_is_calculated = person_total == sum(sources.values()).astype(np.float32)
    counted = {source: amount * share for source, amount in sources.items()}
    # Qualifying farm losses are offset first against other self-employment income
    # (7 CFR 273.11(a)(2)(ii)(A)). The household's losses reduce each member's farm
    # profit in proportion. Losses beyond the farm profit, and the offset against
    # other income, aren't modeled yet (#9673).
    farm_by_person = counted.get(FARM_PROFIT, np.zeros_like(person_total))
    farm_profit = spm_unit.sum(farm_by_person)
    farm_loss = spm_unit.sum(qualifying_farm_loss(person, period) * share)
    profit_left = max_(farm_profit - farm_loss, 0) / where(
        farm_profit > 0, farm_profit, 1
    )
    has_offset = (farm_profit > 0) & (farm_loss > 0)
    counted[FARM_PROFIT] = where(
        spm_unit.project(has_offset),
        farm_by_person * spm_unit.project(profit_left),
        farm_by_person,
    )
    # A total that was entered directly and isn't the sum of the sources stays as
    # entered.
    by_person = where(
        spm_unit.project(has_offset) & total_is_calculated,
        sum(counted.values()),
        person_total * share,
    )
    # Self-employment income net of the expense deduction is computed
    # at the SPM unit level; attribute it to members in proportion to
    # their gross self-employment income. Gross amounts are floored at
    # zero per enterprise, so the attribution ratio is bounded to
    # [0, 1]. Non-countable earners remain in the attribution base, so
    # their shares are dropped rather than reattributed to countable
    # earners.
    countable = person("snap_countable_earner", period)
    gross_self_employment = person("snap_gross_self_employment_income_person", period)
    unit_gross = spm_unit.sum(gross_self_employment)
    unit_net = spm_unit("snap_self_employment_income_after_expense_deduction", period)
    counted_weight = spm_unit.sum(gross_self_employment * countable * share)
    counted_self_employment = (
        unit_net * counted_weight / where(unit_gross > 0, unit_gross, 1)
    )
    each_income = rounding.each_income
    person_each_income = spm_unit.project(each_income)
    # Where each amount rounds, each member's part of self-employment income does.
    counted_by_person = (
        spm_unit.project(unit_net / where(unit_gross > 0, unit_gross, 1))
        * gross_self_employment
        * countable
        * share
    )
    counted_self_employment = where(
        each_income == KEEP_CENTS,
        counted_self_employment,
        spm_unit.sum(round_snap_amount(counted_by_person, person_each_income)),
    )
    if np.any(each_income != KEEP_CENTS):
        # A person with income from more than one earned source has each source
        # rounded by itself, and the rounded amounts add up. A total from one
        # source, or one entered directly, rounds once, as one amount.
        rounded_sources = 0
        sources_with_income = 0
        for amount in counted.values():
            rounded_sources = rounded_sources + round_snap_amount(
                amount, person_each_income
            )
            sources_with_income = sources_with_income + (amount != 0)
        rounds_each = (
            (person_each_income != KEEP_CENTS)
            & total_is_calculated
            & (sources_with_income > 1)
        )
        by_person = round_snap_amount(
            where(rounds_each, rounded_sources, by_person), person_each_income
        )
    total = spm_unit.sum(by_person) + counted_self_employment
    return max_(round_snap_amount(total, rounding.amount), 0)


class snap_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP earned income"
    documentation = "Earned income for calculating the SNAP earned income deduction"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_earned_income(spm_unit, period, parameters, share, rounding)
