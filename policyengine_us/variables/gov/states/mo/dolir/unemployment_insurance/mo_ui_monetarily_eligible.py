from policyengine_us.model_api import *


class mo_ui_monetarily_eligible(Variable):
    documentation = """
    Whether base-period wages meet one of the two tests for an insured worker
    in RSMo § 288.030.1(22)(b) and, for a claimant with an earlier benefit
    year, whether wages earned since that claim was filed meet the § 288.060.4
    test (mo_ui_meets_requalifying_test). That law bars the use of some
    base-period wages, not the claim itself; mo_ui says why the result is the
    same, and when it may not be.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Missouri Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.030",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33833&section=288.036",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
    )

    def formula_2023(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance.eligibility
        high_quarter_wages = person("mo_ui_high_quarter_wages", period)
        base_period_wages = person("mo_ui_base_period_wages", period)
        quarters_with_wages = person("mo_ui_quarters_with_wages", period)

        # Compare wages in cents to preserve equality at the multiplier threshold.
        high_quarter_cents = np.rint(high_quarter_wages.astype(np.float64) * 100)
        base_period_cents = np.rint(base_period_wages.astype(np.float64) * 100)
        meets_high_quarter_test = (
            high_quarter_cents >= p.min_high_quarter_wages * 100
        ) & (base_period_cents >= p.min_total_wages_multiplier * high_quarter_cents)

        # Candidate: us-mo:ui-alternate-wage-test
        meets_alternate_test = (quarters_with_wages >= p.min_quarters_with_wages) & (
            base_period_cents
            >= p.taxable_wage_base_multiplier * p.taxable_wage_base * 100
        )
        meets_base_period_test = meets_high_quarter_test | meets_alternate_test
        return meets_base_period_test & person("mo_ui_meets_requalifying_test", period)
