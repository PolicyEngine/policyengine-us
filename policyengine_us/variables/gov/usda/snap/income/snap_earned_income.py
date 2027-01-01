from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counted_farm_profit import (
    left_blank,
    qualifying_farm_loss,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income_person import (
    counted_earned_sources,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    ROUND_TO_CENTS,
    counted_part,
    is_calculated,
    round_snap_amount,
    snap_rounding,
)


def counted_earned_income(spm_unit, period, parameters, share, rounding):
    """Monthly earned income at each member's counted `share`."""
    person = spm_unit.members
    name = "snap_earned_income_person"
    employment = person(name, period)
    farm_profit = np.zeros_like(employment)
    # The list of SNAP's earned sources starts in 2009. In an earlier month, only a
    # total that was entered gets this far, and it counts as entered.
    has_sources = period.start.year >= 2009
    if has_sources and np.any(person("snap_counted_farm_profit", period) > 0):
        wages, farm_profit = counted_earned_sources(person, period, parameters)
        calculated = (wages + farm_profit).astype(np.float32)
        # In a home with farm profit, somebody else's entered total doesn't take away a
        # person's own earnings.
        has_farm = spm_unit.project(spm_unit.any(farm_profit > 0))
        blank = has_farm & left_blank(person, name, period)
        person_total = where(blank, calculated, employment)
        # A total that was entered directly keeps its amount, so only an exact match
        # with the sum of the two parts is the model's own calculation. To the cent, an
        # entered $1,000 would match parts of $500 and $499.996, which drop to $999.
        has_farm_part = (farm_profit != 0) & (person_total == calculated)
        employment = where(has_farm_part, wages, person_total)
        farm_profit = where(has_farm_part, farm_profit, 0)
    # Self-employment income net of the expense deduction is computed
    # at the SPM unit level; attribute it to members in proportion to
    # their gross self-employment income. Gross amounts are floored at
    # zero per enterprise, so the attribution ratio is bounded to
    # [0, 1]. Non-countable earners remain in the attribution base, so
    # their shares are dropped rather than reattributed to countable
    # earners.
    # Self-employment is never Federal Work-Study pay, so it counts for a
    # participant too. Only a pupil's is excluded (7 CFR 273.9(c)(7)).
    countable = ~person("snap_excluded_child_earner", period)
    gross_self_employment = person("snap_gross_self_employment_income_person", period)
    unit_gross = spm_unit.sum(gross_self_employment)
    unit_net = spm_unit("snap_self_employment_income_after_expense_deduction", period)
    counted_weight = spm_unit.sum(gross_self_employment * countable * share)
    counted_self_employment = (
        unit_net * counted_weight / where(unit_gross > 0, unit_gross, 1)
    )
    each_income = rounding.each_income
    person_each_income = spm_unit.project(each_income)
    is_counted_whole = share == 1
    is_only_self_employed = gross_self_employment == spm_unit.project(unit_gross)
    # Where each amount rounds, each member's part of self-employment income does.
    by_person = (
        spm_unit.project(unit_net / where(unit_gross > 0, unit_gross, 1))
        * gross_self_employment
    )
    # Where a share rounds to the cent, income without costs counts as it was entered.
    # The ratio of net to gross, near one, would add its own storage error.
    has_no_costs = spm_unit.project(is_calculated(unit_net, unit_gross))
    by_person = where(
        (person_each_income == ROUND_TO_CENTS) & has_no_costs,
        gross_self_employment,
        by_person,
    )
    counted_by_person = counted_part(by_person * countable, share, person_each_income)
    counted_self_employment = where(
        each_income == KEEP_CENTS,
        counted_self_employment,
        spm_unit.sum(
            round_snap_amount(
                counted_by_person,
                person_each_income,
                is_counted_whole & is_only_self_employed,
            )
        ),
    )
    # Qualifying farm losses are offset first against other self-employment income
    # (7 CFR 273.11(a)(2)(ii)(A)). The household's losses reduce each member's farm
    # profit in proportion. Losses beyond the farm profit, and the offset against
    # other income, aren't modeled yet (#9673).
    counted_farm = counted_part(farm_profit, share, person_each_income)
    loss = counted_part(qualifying_farm_loss(person, period), share, person_each_income)
    unit_farm = spm_unit.sum(counted_farm)
    unit_loss = spm_unit.sum(loss)
    has_offset = spm_unit.project((unit_farm > 0) & (unit_loss > 0))
    profit_left = max_(unit_farm - unit_loss, 0) / where(unit_farm > 0, unit_farm, 1)
    counted_farm = where(
        has_offset, counted_farm * spm_unit.project(profit_left), counted_farm
    )
    # Where each amount rounds, a person's wages and farm profit round apart.
    total = (
        spm_unit.sum(
            round_snap_amount(
                counted_part(employment, share, person_each_income),
                person_each_income,
                is_counted_whole,
            )
            + round_snap_amount(
                counted_farm, person_each_income, is_counted_whole & ~has_offset
            )
        )
        + counted_self_employment
    )
    return max_(round_snap_amount(total, rounding.amount), 0)


class snap_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP earned income"
    documentation = (
        "Earned income for calculating the SNAP earned income deduction. The model "
        "lists its sources from 2009, so an earlier month needs an entry of "
        "snap_earned_income_person for each person with earnings."
    )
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
