from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    prior_schedule_date,
    uses_prior_schedule,
)
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
    whole_cents,
)


class ak_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the Alaska UI base-period wage tests of AS
    23.20.350 and, if paid in the prior benefit year, the AS 23.20.381(g) pay
    test for a later one (ak_ui_meets_requalifying_test). The law makes the pay
    test a disqualification, not a monetary test. The model applies it here
    because it bars every payment.

    The formula also rejects wage inputs that no real base period could
    produce: base-period wages, high-quarter wages and the number of quarters
    with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring, for a base period of up to eight
    quarters. AS 23.20.376(a) can extend the four-quarter base period by up to
    four quarters. This is an input-consistency check, not a statutory test.
    High-quarter wages left at zero make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Alaska UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.akleg.gov/basis/statutes.asp#23.20.376",
        "https://labor.alaska.gov/news/2008/news08-87.pdf",
        # The test for a later benefit year
        "https://www.akleg.gov/basis/statutes.asp#23.20.381",
        # Subsection (a)(14) puts that test among the nonmonetary ones
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.010",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        minimum = p.min_base_period_wages
        if period.start.year == 2009:
            prior = parameters(prior_schedule_date(period))
            old = prior.gov.states.ak.dol.unemployment_insurance.eligibility
            minimum = where(
                uses_prior_schedule(person, period), old.min_base_period_wages, minimum
            )
        wages = claim_wages(person)("ak_ui_base_period_wages", period)
        adjusted = person("ak_ui_adjusted_base_period_wages", period)
        quarters = person("ak_ui_quarters_with_wages", period)
        # AS 23.20.376(a) extends the base period a quarter for each quarter of
        # incapacity, up to four, and 8 AAC 85.075(b)(5) adds each extension
        # quarter's wages to the matching base-period quarter. Allowing eight
        # quarters keeps the check valid whether the inputs count calendar
        # quarters or the combined ones.
        wage_record_fits = ui_wage_record_fits(
            wages,
            claim_wages(person)("ak_ui_high_quarter_wages", period),
            quarters_with_wages=quarters,
            max_base_period_quarters=8,
        )
        return (
            wage_record_fits
            & (whole_cents(wages) >= whole_cents(minimum))
            & (quarters >= p.min_quarters)
            & (whole_cents(adjusted) >= whole_cents(minimum))
            & person("ak_ui_meets_requalifying_test", period)
        )
