from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)
from policyengine_us.variables.gov.states.hi.dlir.unemployment_insurance.hi_ui_weekly_benefit_amount import (
    weekly_amount,
)


class hi_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Hawaii UI requalifying test for a later benefit year"
    documentation = """
    The HRS § 383-29(a)(5) test for a later benefit year: "no otherwise
    eligible individual who established a prior benefit year under this chapter
    or the unemployment compensation law of any other state, shall be eligible
    to receive benefits in a succeeding benefit year until, during the period
    following the beginning of the prior benefit year, that individual worked
    in covered employment for which wages were paid in an amount equal to at
    least five times the weekly benefit amount established for that individual
    in the succeeding benefit year."

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year, the default, meets it whatever the other
    inputs say. The amount multiplied is the new claim's whole-dollar weekly
    benefit amount, with its minimum and maximum. The test reads neither the
    prior year's weekly benefit amount nor pay from work that is not covered.
    Wages are compared in whole cents. hi_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        # HRS § 383-22(b): weekly benefit amount
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        # HAR §§ 12-5-1 and 12-5-33: covered employment
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=5",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=17",
    )

    def formula(person, period, parameters):
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        wages = whole_cents(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            )
        )

        earnings = whole_cents(max_(person("hi_ui_gross_weekly_earnings", period), 0))
        annual = whole_cents(person("hi_ui_weekly_benefit_amount", period))
        partial = parameters(period).gov.states.hi.dlir.unemployment_insurance.partial
        excess_earnings = max_(earnings - whole_cents(partial.disregard), 0)

        def payable(cents):
            # As in hi_ui_weekly_payable, in cents.
            benefit = np.ceil((cents - excess_earnings) / 100) * 100
            return where(earnings < cents, benefit, 0)

        def meets_requirement(tree, undated):
            ui = tree.gov.states.hi.dlir.unemployment_insurance
            p = ui.eligibility
            cents = annual
            if not undated:
                claim = whole_cents(weekly_amount(person, period, ui.wba))
                # Keep an annual denial if opening the claim would more
                # than double the partial benefit.
                cents = where(payable(annual) > 2 * payable(claim), annual, claim)
            meets_multiple = reaches_multiple(wages, p.requalifying_wba_multiple, cents)
            return (cents > 0) & meets_multiple

        return ~has_prior_benefit_year | meets_at_start(
            person, period, parameters, "2020-01-01", meets_requirement
        )
