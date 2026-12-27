from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)
from policyengine_us.variables.gov.states.ct.dol.unemployment_insurance.ct_ui_weekly_benefit_amount import (
    weekly_amount,
)


class ct_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Connecticut UI requalifying test for a later benefit year"
    documentation = """
    The Conn. Gen. Stat. § 31-236(a)(8) test for a later benefit year. A
    claimant is ineligible if, "having received benefits in a prior benefit
    year, the individual has not again become employed and been paid wages
    since the commencement of said prior benefit year in an amount equal to the
    greater of three hundred dollars or five times the individual's weekly
    benefit rate by an employer subject to the provisions of this chapter or by
    an employer subject to the provisions of any other state or federal
    unemployment compensation law."

    A claimant not marked as paid in an earlier benefit year, the default,
    meets the test whatever the other inputs say. The statute does not say
    which year's rate to multiply. The model uses the new one, as the
    Connecticut Department of Labor's guide does, without the dependency
    allowance. The test reads neither the prior year's weekly benefit amount
    nor pay from work that is not covered. Amounts are compared in whole cents.

    ct_ui says what to enter, and its rules win where the shared claim-history
    inputs' own notes differ: on pay from a job that never stopped, and on
    which earlier year to use if the most recent one paid nothing.
    """
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-236",
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_31Subtitle_31-236Section_31-236-55",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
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

        earnings = whole_cents(person("ct_ui_gross_weekly_earnings", period))
        annual = whole_cents(person("ct_ui_weekly_benefit_amount", period))

        def meets_requirement(tree, undated):
            ui = tree.gov.states.ct.dol.unemployment_insurance
            p = ui.eligibility
            cents = annual
            if not undated:
                claim = whole_cents(weekly_amount(person, period, ui.wba))
                # Near exhaustion of the partial benefit, paying the
                # annual rate can more than double the amount due.
                # Section 31-229 rounds earnings to dollars, then the
                # two-thirds deduction up to a whole dollar.
                dollars = np.floor((earnings + 50) / 100)
                reduction = (
                    np.ceil(np.round(ui.partial.reduction_rate * dollars, 2)) * 100
                )
                due = max_(claim - reduction, 0)
                cents = where(annual - claim > due, annual, claim)
            meets_multiple = reaches_multiple(wages, p.requalifying_wba_multiple, cents)
            return (wages >= whole_cents(p.requalifying_min_wages)) & meets_multiple

        return ~paid_in_prior_benefit_year | meets_at_start(
            person,
            period,
            parameters,
            "2020-10-04",
            meets_requirement,
        )
