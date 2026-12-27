from policyengine_us.model_api import *


class ut_ui_monetarily_eligible(Variable):
    documentation = """
    Utah UI monetary eligibility under § 35A-4-403(1)(f)(i) and
    R994-401-201(5), with the § 35A-4-403(1)(g)(i) test for a later benefit
    year.

    Base-period wages must reach the monetary base period wage requirement
    (§ 35A-4-201(16)) and 1.5 times high-quarter wages, and wages must have
    been paid in at least two base-period quarters, the DWS test that
    § 35A-4-403(1)(f)(i) implies.

    A claimant paid in the preceding benefit year must also have earned enough
    in covered work since that year began (ut_ui_meets_requalifying_test).
    Utah's own rules call a claimant "monetarily eligible" on the base-period
    tests alone (R994-403-102a(1)). The model applies the later-year test here
    because failing it bars every payment.

    The formula also checks that the wage inputs could describe a real
    four-quarter base period. A record with wages in at least two quarters
    must have positive high-quarter wages; the quarter count, an integer
    input, must be from zero through four; and base-period wages cannot exceed
    the number of wage-paying quarters times high-quarter wages because no
    contributing quarter exceeds the highest quarter. The statutory 1.5-times
    test, together with positive high-quarter wages, already implies that
    high-quarter wages do not exceed base-period wages, so no separate check
    of that redundant identity is needed.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Utah Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-201",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.eligibility
        bpw_cents = np.round(
            person("ut_ui_base_period_wages", period).astype(np.float64) * 100
        ).astype(int)
        hqw_cents = np.round(
            person("ut_ui_high_quarter_wages", period).astype(np.float64) * 100
        ).astype(int)
        quarters = person("ut_ui_quarters_with_wages", period)
        minimum_bpw_cents = np.round(np.float64(p.min_base_period_wages) * 100).astype(
            int
        )
        multiple_basis_points = np.round(
            np.float64(p.high_quarter_wage_multiple) * 10_000
        ).astype(int)
        return (
            (bpw_cents >= minimum_bpw_cents)
            & (bpw_cents * 10_000 >= hqw_cents * multiple_basis_points)
            & (quarters >= p.min_quarters_with_wages)
            & (hqw_cents > 0)
            & (quarters >= 0)
            & (quarters <= 4)
            & (bpw_cents <= quarters * hqw_cents)
            & person("ut_ui_meets_requalifying_test", period)
        )
