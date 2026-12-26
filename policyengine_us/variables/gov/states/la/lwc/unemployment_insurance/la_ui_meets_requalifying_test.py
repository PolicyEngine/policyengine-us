from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)
from policyengine_us.variables.gov.states.la.lwc.unemployment_insurance.la_ui_weekly_benefit_amount import (
    weekly_amount,
)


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
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = whole_cents(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            )
        )
        high = whole_cents(person("la_ui_high_quarter_wages", period))

        def meets_requirement(tree, undated):
            ui = tree.gov.states.la.lwc.unemployment_insurance
            p = ui.eligibility
            amount = (
                person("la_ui_weekly_benefit_amount", period)
                if undated
                else weekly_amount(person, period, ui.wba)
            )
            cents = whole_cents(amount)
            meets_multiple = reaches_multiple(wages, p.requalifying_wba_multiple, cents)
            meets_share = reaches_multiple(
                wages, p.requalifying_high_quarter_share, high
            )
            return (high > 0) & (cents > 0) & (meets_share | meets_multiple)

        return ~paid_in_prior_benefit_year | meets_at_start(
            person,
            period,
            parameters,
            "2025-01-01",
            meets_requirement,
            partial_earnings=whole_cents(person("la_ui_gross_weekly_earnings", period)),
        )
