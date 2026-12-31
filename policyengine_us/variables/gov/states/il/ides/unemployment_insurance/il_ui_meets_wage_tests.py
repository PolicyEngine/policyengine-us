from policyengine_us.model_api import *


class il_ui_meets_wage_tests(Variable):
    documentation = """
    Meets the regular base-period wage tests in 820 ILCS 405/500(E).

    These are the statutory tests alone. Section 401(I)(C) counts a spouse as
    a nonworking spouse only when the spouse is ineligible by reason of
    Section 500(E), so the dependent allowance reads this variable rather
    than il_ui_monetarily_eligible, which also applies the wage-record
    consistency check and the § 607(B) test for a later benefit year.
    """

    value_type = bool
    entity = Person
    label = "Meets the Illinois UI base-period wage tests"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=1",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.eligibility
        base_period_wages = person("il_ui_base_period_wages", period).astype(float)
        high_quarter_wages = person("il_ui_high_quarter_wages", period).astype(float)
        wages_outside_high_quarter = np.round(base_period_wages - high_quarter_wages, 2)
        return (base_period_wages >= p.min_base_period_wages) & (
            wages_outside_high_quarter >= p.min_wages_outside_high_quarter
        )
