from policyengine_us.model_api import *


class la_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Louisiana UI requalifying test for a later benefit year"
    documentation = """
    The R.S. 23:1601(9) test for a later benefit year. A claimant is
    disqualified if "he has not, subsequent to the beginning of the next
    preceding benefit year with respect to which he received benefits, had work
    and earned wages for insured work in an amount equal to whichever is the
    lesser of: (i) Three-thirteenths of wages paid to him during that quarter
    of his current base period in which such wages were highest; and (ii) Six
    times the weekly benefit amount applicable to his current benefit year."

    A claimant not marked as paid in an earlier benefit year, the default,
    meets the test whatever the other inputs say. One who is marked as paid and
    fails the base-period tests has no new weekly benefit amount, and so fails
    here too. The test reads neither the earlier year's weekly benefit amount
    nor pay from work that is not insured. Amounts are compared in whole cents,
    with three-thirteenths of high-quarter wages rounded up to a cent. la_ui
    says what to enter, and which earlier year to use if the most recent one
    paid nothing.
    """
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        high_quarter_wages = person("la_ui_high_quarter_wages", period)
        new_wba = person("la_ui_weekly_benefit_amount", period)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        high_quarter_cents = np.round(high_quarter_wages.astype(np.float64) * 100)
        # Round 3/13 up to a cent, so that no shortfall passes. Rounding to six
        # decimals first keeps float error from pushing an exact cent up to the next.
        share_cents = np.ceil(
            np.round(p.requalifying_high_quarter_share * high_quarter_cents, 6)
        ).astype(int)
        multiple = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        multiple_cents = np.round(multiple * 100).astype(int)
        threshold_cents = min_(share_cents, multiple_cents)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
