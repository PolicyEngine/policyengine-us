from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    _sum_test,
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)
from policyengine_us.variables.gov.states._ui_wages_left import ui_wages_left_fit
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._unbounded_weekly_amount import (
    nd_ui_unbounded_weekly_amount,
)
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._wages_used import (
    nd_ui_wages_used,
)


class nd_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for North Dakota Unemployment Insurance: wages in at
    least two base-period quarters, base-period wages of at least 1.5 times the
    highest quarter's, and a weekly benefit amount of at least $43 (N.D.C.C.
    § 52-06-04(1)(b) and (2)).

    A claimant who falls short of nd_ui_meets_requalifying_test loses any wages
    earned between the end of the earlier base period and the earlier filing,
    under the same section. All three tests then use the wages left, entered in
    the five inputs whose names end in "after_removal". As the model
    reads the law, the full record need not meet the three tests, and a
    claimant who meets the requalifying test keeps the full record, even if it
    is the one that fails.

    A claimant who was paid in the earlier benefit year must also have pay for
    some work since that year began: a cent or more in either
    unemployment_insurance_wages_since_prior_benefit_year or
    unemployment_insurance_insured_wages_since_prior_benefit_year. Federal law
    requires a state's law to ask such a claimant for work (26 U.S.C.
    § 3304(a)(7)). Asking for it here is the model's choice. nd_ui explains.

    For a claimant who falls short, and only then, the formula also checks the
    entries for typing errors:
    - The wages left must be a real record. The highest quarter, the second,
      the third and the fourth run from most to least, and as many of them hold
      wages as the number of quarters says.
    - They must be able to come from the full record. The total, the number of
      quarters and the highest, second, third and fourth quarters can't rise
      when wages are taken out. A quarter that is gone must have held at least
      a cent.
    These are not statutory tests. They do not catch every record that could
    not happen. They take the full record as possible and do not check that it
    is. Passing them does not show that the right wages were taken out.

    The fourth quarter is the total less the other three, so the rounding of
    each amount adds up in it. The checks allow for the most that storing the
    amounts can put them off, before and after they grow into a later year. So
    these checks refuse a real record only if incomes fell and some quarter held
    only a cent or a few. In exchange, entries that are off by a cent can pass
    once the full total is about $12,000 or more, or about $5,000 after growth
    if a quarter disappears. Larger wages can be further off.

    The 1.5-times test has no allowance. The wages left keep every cent. The
    full record does not when a total is above $131,072, so a claimant with all
    the wages in, within a few cents of the line, can land on either side of
    it: a cent or two just above $131,072, about 20 cents at $2 million. Wages of any
    size that carry into a later year can also land on either side if they are
    within about a cent of the line, because the test reads each grown amount
    to its nearest cent. So enter them again for that year.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for North Dakota Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        # PDF pages 7-8
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor, Unemployment Insurance Program Letter 18-92
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance
        names = (
            "nd_ui_high_quarter_wages",
            "nd_ui_second_high_quarter_wages",
            "nd_ui_third_high_quarter_wages",
            "nd_ui_base_period_wages",
            "nd_ui_quarters_with_wages",
        )
        # The wages that the claim rests on.
        high, second, third, total, quarters = nd_ui_wages_used(person, period, *names)
        wba = person("nd_ui_weekly_benefit_amount", period)
        raw_wba = nd_ui_unbounded_weekly_amount(high, second, third, p.wba.divisor)
        high_cents = whole_cents(high)
        third_cents = whole_cents(third)
        total_cents = whole_cents(total)
        meets_multiplier = reaches_multiple(
            total_cents, p.eligibility.high_quarter_multiplier, high_cents
        )
        # Check the entries of a claimant who falls short: whether the wages left, which
        # are then the wages used, are a real record and can come from the full one.
        # What the three highest quarters leave of the total is the fourth quarter: from
        # a cent to the third quarter's wages if there are four, and nothing if not.
        has_fourth = quarters == 4
        at_most_zero = _sum_test({"b": total, "h": high, "s": second, "t": third})
        wages_left_fit = (
            ui_wage_record_fits(total, high, second, quarters_with_wages=quarters)
            & where(quarters >= 3, third_cents > 0, third_cents == 0)
            & (third_cents <= whole_cents(second))
            & at_most_zero(extra_quarters=has_fourth, h=1, s=1, t=1, b=-1)
            & at_most_zero(b=1, h=-1, s=-1, t=-1 - has_fourth.astype(int))
            & ui_wages_left_fit(
                person("nd_ui_base_period_wages", period),
                total,
                [person(name, period) for name in names[:3]],
                [high, second, third],
                person("nd_ui_quarters_with_wages", period),
                quarters,
            )
        )
        # 26 U.S.C. 3304(a)(7): pay for any work since the earlier year began.
        pay_since = max_(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
        )
        was_paid = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        has_worked_since = ~was_paid | (whole_cents(pay_since) > 0)
        return (
            (quarters >= p.eligibility.quarters)
            & meets_multiplier
            & (raw_wba >= p.wba.min_amount)
            & (wba > 0)
            & (person("nd_ui_meets_requalifying_test", period) | wages_left_fit)
            & has_worked_since
        )
