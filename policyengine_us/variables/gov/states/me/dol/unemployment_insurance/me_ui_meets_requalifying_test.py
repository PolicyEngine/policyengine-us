from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_weekly_benefit_amount import (
    weekly_amount,
)


class me_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maine UI requalifying test for a later benefit year"
    documentation = """
    The 26 M.R.S. § 1192-A(2)(F) test for a later benefit year: "an individual
    may not receive benefits in a benefit year unless, subsequent to the
    beginning of the next preceding benefit year during which that individual
    received benefits, that individual performed services and earned
    remuneration for such services in an amount equal to or greater than 8
    times that individual's weekly benefit amount in employment by an employer
    in the benefit year being established."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the new claim's,
    without the dependents' allowance. Only covered work counts, so the test
    reads the insured-wages input and not the any-work one. Amounts are
    compared in whole cents. This test does not check base-period wages:
    me_ui_monetarily_eligible does. me_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3"
    )

    def formula(person, period, parameters):
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = whole_cents(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            )
        )

        earnings = whole_cents(person("me_ui_gross_weekly_earnings", period))
        annual = whole_cents(person("me_ui_weekly_benefit_amount", period))

        def meets_requirement(tree, undated):
            ui = tree.gov.states.me.dol.unemployment_insurance
            p = ui.eligibility
            cents = annual
            if not undated:
                claim = whole_cents(weekly_amount(person, period, ui.wba))
                # Near exhaustion of the partial benefit, paying the
                # annual rate can more than double the amount due.
                disregard = whole_cents(
                    parameters(
                        period
                    ).gov.states.me.dol.unemployment_insurance.partial.disregard
                )
                reduction = max_(earnings - disregard, 0)
                due = np.floor(max_(claim - reduction, 0) / 100) * 100
                cents = where(annual - claim > due, annual, claim)
            meets_multiple = reaches_multiple(wages, p.requalifying_wba_multiple, cents)
            return (cents > 0) & meets_multiple

        return ~paid_in_prior_benefit_year | meets_at_start(
            person,
            period,
            parameters,
            "2023-06-01",
            meets_requirement,
            # A benefit year begins on the Sunday of the filing week or, for a
            # mailed claim, on "The Sunday of the week prior to the week in which
            # the envelope containing his initial claim is postmarked if the
            # claimant last worked during that prior week" (Rules 12-172, ch. 3,
            # § 1(G)(3)). The postmark week ends 13 days after the start.
            last_filing_day=13,
            maximum="gov.states.me.dol.unemployment_insurance.wba.max_amount",
        )
