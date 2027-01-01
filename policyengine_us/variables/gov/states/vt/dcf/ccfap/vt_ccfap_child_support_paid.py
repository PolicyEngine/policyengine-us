from policyengine_core.periods import instant
from policyengine_us.model_api import *


class vt_ccfap_child_support_paid(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    unit = USD
    label = "Calculated monthly Vermont CCFAP child support paid to another household"
    documentation = (
        "For the payer, enter vt_ccfap_child_support_verified_monthly, which "
        "can count before February 2026. From February 2026, use a payment "
        "schedule such as vt_ccfap_child_support_paid_weekly or enter both "
        "vt_ccfap_child_support_history_total and vt_ccfap_child_support_history_months."
    )
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=10",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=10",
    )

    def formula(person, period, parameters):
        return person("vt_ccfap_child_support_verified_monthly", period)

    def formula_2026_02_01(person, period, parameters):
        # Use the manual's February 2 effective date in its first model month.
        date = max(period.start, instant("2026-02-02"))
        p = parameters(date).gov.states.vt.dcf.ccfap.income.support_payment_factors
        weekly = person("vt_ccfap_child_support_paid_weekly", period)
        biweekly = person("vt_ccfap_child_support_paid_biweekly", period)
        semimonthly = person("vt_ccfap_child_support_paid_semimonthly", period)
        monthly = person("vt_ccfap_child_support_paid_monthly", period)
        scheduled = (
            max_(weekly, 0) * p.weekly
            + max_(biweekly, 0) * p.biweekly
            + max_(semimonthly, 0) * p.semimonthly
            + max_(monthly, 0) * p.monthly
        )

        # A valid history length selects the payment history method.
        months = person("vt_ccfap_child_support_history_months", period)
        paid = person("vt_ccfap_child_support_history_total", period)
        calculated = where(
            (months >= 1) & (months <= MONTHS_IN_YEAR),
            max_(paid, 0) / max_(months, 1),
            scheduled,
        )
        verified = person("vt_ccfap_child_support_verified_monthly", period)
        return where(verified != 0, verified, calculated)


class vt_ccfap_child_support_verified_monthly(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Verified monthly Vermont CCFAP child support expense"
    documentation = (
        "Verified monthly amount of regular child support paid to another "
        "household. A nonzero amount replaces schedule or history calculations "
        "for this person. Enter $500 for one month or $6,000 for a year of "
        "$500 monthly payments. Verified amounts can count before February 2026."
    )


class vt_ccfap_child_support_paid_weekly(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    label = "Weekly scheduled Vermont CCFAP child support payment"
    documentation = (
        "Enter the weekly amount, even for a full year. Schedules count from "
        "February 2026. For families with different partial-year payment dates, "
        "calculate separately or enter each month explicitly for each payer."
    )


class vt_ccfap_child_support_paid_biweekly(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    label = "Biweekly scheduled Vermont CCFAP child support payment"
    documentation = (
        "Total amount per two weeks of regular support paid to other households."
    )


class vt_ccfap_child_support_paid_semimonthly(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    label = "Semimonthly scheduled Vermont CCFAP child support payment"
    documentation = (
        "Total amount per half month of regular support paid to other households."
    )


class vt_ccfap_child_support_paid_monthly(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Monthly scheduled Vermont CCFAP child support payment"
    documentation = (
        "Enter $500 for one month or $6,000 for a year of $500 monthly payments "
        "to other households. Scheduled payments count from February 2026."
    )


class vt_ccfap_child_support_history_total(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    label = "Vermont CCFAP child support payment history total"
    documentation = (
        "Total regular support paid to other households over the history period."
    )


class vt_ccfap_child_support_history_months(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Full months in the Vermont CCFAP child support payment history"
    documentation = (
        "Enter 1 to 12 full months to use the payment history instead of "
        "scheduled payments. Use 0 to use scheduled payments."
    )
