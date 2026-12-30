from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)


class la_oss(Variable):
    value_type = float
    entity = Person
    label = "Louisiana Optional State Supplement (OSS)"
    unit = USD
    definition_period = MONTH
    defined_for = "la_oss_eligible"
    reference = (
        # PDF pages 4, 9, 13, 16-17
        "https://web.archive.org/web/20170212004403id_/http://dhh.louisiana.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=4",
        # PDF pages 2-3
        "https://web.archive.org/web/20251009123359id_/https://www.ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/J-0000.pdf#page=2",
        # PDF pages 24, 28-29
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/I-1530.pdf#page=24",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/la.html",
    )
    documentation = (
        "Gross income spreads evenly over the year unless the month's amount is "
        "entered in medicaid_ltss_reported_gross_earned_income or "
        "medicaid_ltss_reported_gross_unearned_income; enter zero when it stops. "
        "Without gross income, SSI countable income stands in for it. SSI's "
        "exclusions make that figure lower than gross income, so the payment "
        "can be too high."
    )

    def formula(person, period, parameters):
        # Earlier years follow the 2011 SSA state profile.
        p = parameters(period).gov.states.la.hhs.oss
        ssi = person("ssi", period)
        countable_income = person("ssi_countable_income_monthly", period)
        raw = p.personal_care_needs_allowance - ssi - countable_income
        return min_(max_(raw, 0), p.maximum_payment)

    def formula_2016_12_02(person, period, parameters):
        p = parameters(period).gov.states.la.hhs.oss
        # H-831.6 uses gross income before the separate patient-liability
        # deductions. The federal SSI payment is part of that income.
        # I-1530 counts pensions and seasonal pay in the month received, so an
        # amount entered for the month replaces a twelfth of the year.
        month_earned = person("medicaid_ltss_reported_gross_earned_income", period)
        month_unearned = person("medicaid_ltss_reported_gross_unearned_income", period)
        earned_entered = month_earned >= 0
        unearned_entered = month_unearned >= 0
        earned = where(
            earned_entered,
            month_earned,
            max_(person("ssi_earned_income", period), 0),
        )
        sources = ssi_gross_unearned_sources(parameters, period)
        annual_unearned = max_(add(person, period.this_year, sources), 0)
        unearned = where(
            unearned_entered, month_unearned, annual_unearned / MONTHS_IN_YEAR
        )
        gross = earned + unearned
        # H-830.2 and H-831.4 exclude VA Aid and Attendance from gross
        # income. Apply that rule only to the income that includes it, which
        # is the month's unearned entry or else the annual veterans benefits.
        aid = person("medicaid_ltss_va_aid_and_attendance_income", period)
        veterans = max_(person("veterans_benefits", period), 0)
        excluded = clip(aid, 0, where(unearned_entered, unearned, veterans))
        # Keep the available income estimate for records with only an
        # SSI countable-income budget and no underlying income sources.
        other = where(
            earned_entered | unearned_entered | (gross > 0),
            gross - excluded,
            person("ssi_countable_income_monthly", period),
        )
        balance = (
            p.personal_care_needs_allowance - person("ssi", period) - max_(other, 0)
        )
        payment = clip(balance, p.minimum_payment, p.maximum_payment)
        return where(balance >= p.minimum_due, payment, 0)
