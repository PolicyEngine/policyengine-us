from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class ga_ui_weekly_benefit_amount(Variable):
    documentation = """
    The claim's weekly benefit amount, or zero if base-period wages fail the
    tests of O.C.G.A. § 34-8-193(a) and (b). For a later claim this is the new
    claim's amount, which the § 34-8-193(g) test multiplies by ten. It stays
    positive for a claimant who fails only that test, though ga_ui then pays
    nothing.
    """

    value_type = float
    entity = Person
    label = "Georgia UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    # PDF pages 67-68
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ga.dol.unemployment_insurance
        # Work in whole cents before comparing, adding and dividing.
        high = whole_cents(person("ga_ui_high_quarter_wages", period))
        second_high = whole_cents(person("ga_ui_second_high_quarter_wages", period))
        base_wages = whole_cents(person("ga_ui_base_period_wages", period))
        paid_quarters = person("ga_ui_quarters_with_wages", period)

        standard_ratio_met = reaches_multiple(
            base_wages, p.eligibility.bpw_to_hqw_multiplier, high
        )
        standard_amount = (high + second_high) / (p.wba.standard_divisor * 100)
        alternate_amount = high / (p.wba.alternate_divisor * 100)
        calculated_amount = np.floor(
            where(standard_ratio_met, standard_amount, alternate_amount)
        )
        # Candidate: us-ga:ui-employer-handbook-weekly-minimum
        weekly_amount = clip(calculated_amount, p.wba.min_amount, p.wba.max_amount)
        # Use the established weekly amount, including the statutory cap.
        # Candidate: us-ga:ui-alternate-forty-times-inclusive
        alternate_ratio_met = reaches_multiple(
            base_wages, p.eligibility.bpw_to_wba_multiplier, weekly_amount * 100
        )
        qualifies = (
            (paid_quarters >= p.eligibility.quarters_with_wages)
            & (calculated_amount > p.wba.qualifying_threshold)
            & (standard_ratio_met | alternate_ratio_met)
        )
        return where(qualifies, weekly_amount, 0)
