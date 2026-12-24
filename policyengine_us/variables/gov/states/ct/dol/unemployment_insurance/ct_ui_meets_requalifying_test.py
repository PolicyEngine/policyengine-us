from policyengine_us.model_api import *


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
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        required = max_(
            p.requalifying_min_wages,
            p.requalifying_wba_multiple * weekly_benefit_amount,
        )
        required_cents = np.round(required * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        return ~paid_in_prior_benefit_year | (wage_cents >= required_cents)
