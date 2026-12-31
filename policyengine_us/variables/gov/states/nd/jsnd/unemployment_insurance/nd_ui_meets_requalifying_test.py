from policyengine_us.model_api import *


class nd_ui_meets_requalifying_test(Variable):
    documentation = """
    Whether a claimant with an earlier benefit year has earned "wages for
    insured work in an amount equal to at least ten times the individual's
    current weekly benefit amount" since filing the earlier claim (N.D.C.C.
    § 52-06-04(2)).

    The model applies the test whether or not the earlier year paid anything. A
    claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the new claim's, worked out from
    all of its base-period wages
    (nd_ui_weekly_benefit_amount_with_all_wages). The test reads neither the
    earlier year's weekly benefit amount nor pay from work that is not insured.
    Amounts are compared in whole cents. A claimant who was paid in the earlier
    year also needs pay from some work of any kind since it began, which
    nd_ui_monetarily_eligible checks.

    A claimant who meets the test keeps all the base-period wages. One who
    falls short loses any earned from the day after the earlier base period
    ended to the day the earlier claim was filed, and the claim rests on the
    wages left.
    nd_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the North Dakota UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/cencode/t52c06.pdf#page=8"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        new_wba = person("nd_ui_weekly_benefit_amount_with_all_wages", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # The multiple and the amount are whole numbers, so the threshold is too.
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
