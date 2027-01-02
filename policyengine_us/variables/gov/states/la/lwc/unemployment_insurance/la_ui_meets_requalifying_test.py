from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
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
        high = whole_cents(claim_wages(person)("la_ui_high_quarter_wages", period))

        earnings = whole_cents(person("la_ui_gross_weekly_earnings", period))
        annual = whole_cents(person("la_ui_weekly_benefit_amount", period))

        def meets_requirement(tree, undated):
            ui = tree.gov.states.la.lwc.unemployment_insurance
            p = ui.eligibility
            cents = annual
            if not undated:
                claim = whole_cents(weekly_amount(person, period, ui.wba))
                # A continuing claim may cover weeks before the August
                # change. Use the smaller disregard to bound what is due.
                disregard = min_(
                    claim * ui.partial.disregard_rate,
                    whole_cents(ui.partial.disregard_cap),
                )
                due = (
                    np.floor(max_(claim - max_(earnings - disregard, 0), 0) / 100) * 100
                )
                due = where(earnings < claim, due, 0)
                paid = whole_cents(person("la_ui_weekly_payable", period))
                # Keep an annual denial if opening the claim would more
                # than double the partial benefit.
                cents = where((paid > 2 * due) & (annual > claim), annual, claim)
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
            # With good cause for filing late, the claim still counts from "the
            # calendar week in which the individual becomes unemployed", if he
            # registers "within a period of seven days after such first day" or
            # "by mail within 14 days after the commencement of such
            # unemployment" (La. Admin. Code tit. 40, pt. IV, § 325(B)(2)).
            # Fourteen days after that week's Saturday are 20 after the start.
            # The rule also allows the next day with itinerant service. It sets
            # no limit for that day, so it is not covered here.
            last_filing_day=20,
            maximum="gov.states.la.lwc.unemployment_insurance.wba.max_amount",
        )
