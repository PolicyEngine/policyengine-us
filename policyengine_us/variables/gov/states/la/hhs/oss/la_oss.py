from policyengine_us.model_api import *


class la_oss(Variable):
    value_type = float
    entity = Person
    label = "Louisiana Optional State Supplement (OSS)"
    unit = USD
    definition_period = MONTH
    defined_for = "la_oss_eligible"
    reference = (
        # PDF pages 2-3
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/J-0000.pdf#page=2",
        # PDF pages 4, 16-17
        "https://web.archive.org/web/20170212004403id_/http://dhh.louisiana.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=4",
        # PDF pages 24, 28-29
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/I-1530.pdf#page=24",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/la.html",
    )
    documentation = (
        "Gross income spreads evenly over the year unless the month's amount is "
        "entered in medicaid_ltss_reported_gross_earned_income or "
        "medicaid_ltss_reported_gross_unearned_income; enter zero when it stops. "
        "Give any SSI inside the unearned entry in medicaid_ltss_ssi_income, so "
        "that it counts once. "
        "Without gross income, SSI countable income stands in for it. SSI's "
        "exclusions make that figure lower than gross income, so the payment "
        "can be too high."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.hhs.oss
        # H-831.6 and J-300 subtract gross income, including SSI. I-1530 counts
        # pensions and seasonal pay in the month received.
        earned_entered = (
            person("medicaid_ltss_reported_gross_earned_income", period) >= 0
        )
        unearned_entered = (
            person("medicaid_ltss_reported_gross_unearned_income", period) >= 0
        )
        # The month's unearned entry can include SSI, which is subtracted below.
        entry_ssi = where(
            unearned_entered, max_(person("medicaid_ltss_ssi_income", period), 0), 0
        )
        unearned = max_(
            person("medicaid_ltss_gross_unearned_income", period) - entry_ssi, 0
        )
        gross = person("medicaid_ltss_gross_earned_income", period) + unearned
        month_entered = earned_entered | unearned_entered
        gross_known = month_entered | (gross > 0)
        # Some records hold only SSI countable income. Use it as an estimate,
        # and don't raise what it leaves to the minimum payment.
        estimate = max_(person("ssi_countable_income_monthly", period), 0)
        income = where(gross_known, gross, estimate)
        balance = p.personal_care_needs_allowance - person("ssi", period) - income
        minimum_payment = where(gross_known, p.minimum_payment, 0)
        payment = clip(balance, minimum_payment, p.maximum_payment)
        return where(balance >= p.minimum_due, payment, 0)
