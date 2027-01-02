from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    ui_wage_record_fits,
)
from policyengine_us.variables.gov.states._ui_wages_left import (
    read_wages_left,
    ui_wages_left_fit,
)


class de_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for Delaware Unemployment Insurance: base-period wages
    of at least $720, and of at least 36 times the weekly benefit amount or
    short of that by no more than $180 (19 Del. C. § 3315(6)a.). A shortfall
    within the $180 lowers the weekly benefit (de_ui_weekly_benefit_amount).

    A claimant who falls short of de_ui_meets_requalifying_test loses any wages
    paid after the earlier base period and before the earlier filing
    (§ 3315(6)b.). The tests then use the wages left, entered in the three
    inputs whose names end in "after_removal", and the weekly benefit amount
    they give.

    A claimant who was paid in the earlier benefit year must also have pay for
    some work since that year began: a cent or more in either
    unemployment_insurance_wages_since_prior_benefit_year or
    unemployment_insurance_insured_wages_since_prior_benefit_year. Delaware's
    law does not ask for it. Federal law requires a state's law to ask such a
    claimant for work (26 U.S.C. § 3304(a)(7)). Asking for it here is the
    model's choice. de_ui explains.

    Because § 3313(t) sets the weekly benefit at 1/46 of the two highest
    quarters' wages, base-period wages that include those quarters meet the
    36-times test whenever that 1/46 share is at least $20. The test and the
    $180 bind only when the $20 minimum raises the weekly benefit, and there
    the $720 floor decides eligibility.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period, high-quarter and second-highest quarter wages
    must meet the necessary conditions listed in the _ui_wage_records module
    docstring. High-quarter wages left at zero make the claimant ineligible. So
    do second-highest quarter wages left at zero while base-period wages exceed
    high-quarter wages.

    For a claimant who falls short, the full record and the wages left must
    each meet those conditions, and the two are compared to catch typing
    errors. The highest quarter, the second-highest and the total left can't be
    larger than the full record's. Neither can what is left in the other two
    quarters, beyond what rounding in storage can explain. From a full record of
    about $16,000, or $12,000 if the amounts grew into a later year, that can
    explain a cent, so wages left that are a cent too high can pass. The larger
    the amounts, the further off they can be.

    These are input-consistency checks, not statutory tests. They do not catch
    every record that could not happen. The comparison takes the full record as
    possible and does not show that it is. The checks know no dates: two records
    can pass although the dates of the claims would not let those wages be lost.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Delaware Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor, Unemployment Insurance Program Letter 18-92
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.eligibility
        meets_test = person("de_ui_meets_requalifying_test", period)
        high = claim_wages(person)("de_ui_high_quarter_wages", period)
        second = claim_wages(person)("de_ui_second_high_quarter_wages", period)
        total = claim_wages(person)("de_ui_base_period_wages", period)
        total_left, high_left, second_left = read_wages_left(
            claim_wages(person),
            period,
            "de_ui_base_period_wages",
            "de_ui_high_quarter_wages",
            "de_ui_second_high_quarter_wages",
        )
        full_record_fits = ui_wage_record_fits(
            total, high, second_high_quarter_wages=second
        )
        wages_left_fit = ui_wage_record_fits(
            total_left, high_left, second_high_quarter_wages=second_left
        ) & ui_wages_left_fit(
            total, total_left, (high, second), (high_left, second_left)
        )
        # The wages that the claim rests on.
        base_period_wages = where(meets_test, total, total_left)
        unreduced_wba = person("de_ui_unreduced_weekly_benefit_amount", period)
        required_wages = p.wba_multiplier * unreduced_wba
        shortfall = max_(required_wages - base_period_wages, 0)
        # A zero shortfall meets the 36-times test outright; a positive one up
        # to the tolerance qualifies with a reduced weekly benefit.
        within_tolerance = shortfall <= p.shortfall_tolerance
        meets_floor = base_period_wages >= p.min_base_period_wages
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
        has_worked_since = ~was_paid | (nearest_cents(pay_since) > 0)
        return (
            full_record_fits
            & (meets_test | wages_left_fit)
            & has_worked_since
            & within_tolerance
            & meets_floor
        )
