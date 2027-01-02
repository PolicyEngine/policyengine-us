from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
    whole_cents,
)
from policyengine_us.variables.gov.states._ui_wages_left import (
    read_wages_left,
    ui_wages_left_fit,
)
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._wages_used import (
    claim_wages,
    wages_used,
)


class sd_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for South Dakota Unemployment Insurance: at least $728
    in the highest quarter, and at least 20 times the weekly benefit amount in
    the rest of the base period (SDCL § 61-6-4).

    A claimant who falls short of sd_ui_meets_requalifying_test can lose wages
    (§ 61-6-36). Both tests then use the wages left, entered in the two
    inputs whose names end in "after_removal", and the weekly benefit amount
    they give. As the model reads the law, the full record need not meet the
    two tests, and a claimant who meets the requalifying test keeps the full
    record, even if it is the one that fails.

    A claimant who was paid in the earlier benefit year must also have pay for
    some work since that year began: a cent or more in either
    unemployment_insurance_wages_since_prior_benefit_year or
    unemployment_insurance_insured_wages_since_prior_benefit_year. Federal law
    requires a state's law to ask such a claimant for work (26 U.S.C.
    § 3304(a)(7)). Asking for it here is the model's choice. sd_ui explains.

    For a claimant who falls short, and only then, the formula also checks the
    entries for typing errors:
    - The wages left must be a real record: a highest quarter above zero, and a
      total from one to four times that quarter.
    - They must be able to come from the full record. The highest quarter and
      the total can't be larger than the full record's, and the total must fall
      by at least as much as the highest quarter.
    - No real record is refused, as entered or after all four amounts grow into
      a later year. The checks compare sums and multiples as stored, allowing
      only for the rounding of storing each amount, and one amount against
      another to the nearest cent. So some records pass that could not happen:
      by a cent from a full total of about $15,000, by up to 6 cents at $100,000 and
      by about a dollar at $2 million.
    These are not statutory tests, and they do not catch every record that
    could not happen. They compare the wages left with the full record and do
    not check whether the full record itself is possible.

    The 20-times test is exact to the cent. A claim that began last year, entered
    with a negative start day, keeps last year's wages. Without that day, wages that
    carry into a later year grow with incomes, while the weekly amount has a fixed
    maximum. So wages just short of the limit can then reach it.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for South Dakota UI"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-4.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor, Unemployment Insurance Program Letter 18-92
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance
        meets_test = person("sd_ui_meets_requalifying_test", period)
        wages = claim_wages(person)
        high_quarter_wages = wages_used(person, period, "sd_ui_high_quarter_wages")
        total_left, high_quarter_left = read_wages_left(
            wages, period, "sd_ui_base_period_wages", "sd_ui_high_quarter_wages"
        )
        wba = person("sd_ui_weekly_benefit_amount", period)
        total = wages("sd_ui_base_period_wages", period)
        high_quarter = wages("sd_ui_high_quarter_wages", period)
        # Rounding to a millionth of a dollar removes float64 noise, so that wages
        # exactly at the limit meet it.
        wages_outside_high_quarter = np.round(
            where(
                meets_test,
                max_(total - high_quarter, 0),
                total_left - high_quarter_left,
            ),
            6,
        )
        # These checks compare sums and multiples as stored, and one amount against
        # another to the nearest cent.
        wages_left_are_possible = ui_wage_record_fits(
            total_left, high_quarter_left
        ) & ui_wages_left_fit(total, total_left, (high_quarter,), (high_quarter_left,))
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
            (high_quarter_wages >= p.eligibility.min_high_quarter_wages)
            & (
                wages_outside_high_quarter
                >= p.eligibility.outside_high_quarter_wba_multiplier * wba
            )
            & (meets_test | wages_left_are_possible)
            & has_worked_since
        )
