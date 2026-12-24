from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)
from policyengine_us.variables.gov.states._ui_wages_left import (
    ROUNDING_ALLOWANCE_CENTS,
    ui_wages_left_fit,
)


class dc_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for District of Columbia Unemployment Insurance under
    D.C. Code § 51-107(c): enough wages in the highest quarter and in the whole
    base period, wages in at least two quarters, and a total of 1.5 times the
    highest quarter, or up to $70 less. Wages in that quarter above the amount
    needed for the maximum weekly benefit are left out of the last test.

    A claimant who falls short of dc_ui_meets_requalifying_test loses some
    wages under the same section. Every test then uses the wages left, entered
    in the three inputs whose names end in "after_removal". As the model reads
    the law, the full record need not meet the tests. A claimant who meets the
    requalifying test keeps the full record, even if it is the one that fails.

    A claimant who was paid in the earlier benefit year must also have a cent
    or more of covered pay for work since that year began. Asking for it is the
    model's choice, which dc_ui explains.

    For a claimant who falls short, the formula also refuses entries that could
    not happen:
    - The wages left must fit in the number of quarters left, none above the
      highest.
    - The highest quarter, the total and the number of quarters can't be larger
      than in the full record.
    - The total must fall by at least as much as the highest quarter does, and
      by a cent more for each quarter that disappears.
    The model rounds amounts that grow into a later year, each on its own. So
    the wages left may be up to a dollar too much for their quarters, and, if
    no quarter disappears, the total may fall by up to a dollar too little.
    Storing an amount above $131,072 can also put it off by some cents or more,
    and the checks allow for that. After amounts have grown, a claim that loses
    a quarter with only a few cents in it, or keeps one with a single cent, can
    still be refused. Entering the wages again for the new year avoids that.
    These checks catch entry errors. They are not in the law, and they do not
    catch every record that could not happen.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for District of Columbia Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
        "https://caselaw.findlaw.com/court/dc-court-of-appeals/1263185.html",
        "https://www.law.cornell.edu/uscode/text/26/3304",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        meets_test = person("dc_ui_meets_requalifying_test", period)
        high = person("dc_ui_high_quarter_wages", period)
        total = person("dc_ui_base_period_wages", period)
        quarters = person("dc_ui_quarters_with_wages", period)
        high_left = person("dc_ui_high_quarter_wages_after_removal", period)
        total_left = person("dc_ui_base_period_wages_after_removal", period)
        quarters_left = person("dc_ui_quarters_with_wages_after_removal", period)
        # The wages that the claim rests on.
        high_used = where(meets_test, high, high_left)
        total_used = where(meets_test, total, total_left)
        quarters_used = where(meets_test, quarters, quarters_left)
        # § 51-107(c)(2) excludes high-quarter wages above those necessary
        # for the maximum WBA when applying the 1.5-times test.
        high_quarter_for_test = min_(high_used, p.wba.max_amount * p.wba.divisor)
        meets_multiplier_with_tolerance = reaches_multiple(
            whole_cents(total_used) + p.eligibility.multiplier_tolerance * 100,
            p.eligibility.base_period_wages_multiplier,
            whole_cents(high_quarter_for_test),
        )
        # Equal quarters can add up to a few cents less than a total that was rounded
        # as it grew. So the record check takes off up to a dollar of the excess.
        total_left_cents = whole_cents(total_left)
        checked_total_cents = max_(
            min_(total_left_cents, quarters_left * whole_cents(high_left)),
            total_left_cents - ROUNDING_ALLOWANCE_CENTS,
        )
        wages_left_are_possible = ui_wage_record_fits(
            checked_total_cents / 100, high_left, quarters_with_wages=quarters_left
        ) & ui_wages_left_fit(
            total, total_left, (high,), (high_left,), quarters, quarters_left
        )
        # A claimant paid in the earlier year needs covered pay for work since.
        was_paid = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages_since = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        has_worked_since = ~was_paid | (whole_cents(wages_since) > 0)
        return (
            (high_used >= p.eligibility.min_high_quarter_wages)
            & (total_used >= p.eligibility.min_base_period_wages)
            & (quarters_used >= p.eligibility.min_quarters_with_wages)
            & meets_multiplier_with_tolerance
            & (meets_test | wages_left_are_possible)
            & has_worked_since
        )
