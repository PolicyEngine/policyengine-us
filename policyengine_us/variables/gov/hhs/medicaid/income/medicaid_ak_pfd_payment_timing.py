from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)


class MedicaidAKPFDPaymentTiming(Enum):
    UNKNOWN = "Receipt month unknown"
    INCOME_MONTH = "Received in the Medicaid income month"
    OTHER_MONTH = "Received in another month"
    USE_SCHEDULE = "Estimate timing from the assessment month"


def scheduled_relief_month(person, period, parameters):
    month = person("medicaid_ak_pfd_income_month", period)
    scheduled = parameters(period).gov.states.ak.dor.combined_pfd_payment_month
    return (scheduled > 0) & (month == scheduled)


class medicaid_ak_pfd_payment_timing(Variable):
    value_type = Enum
    possible_values = MedicaidAKPFDPaymentTiming
    # Core fills omitted entries with the default when another person
    # supplies timing. Distinguish those entries from an explicit UNKNOWN.
    default_value = MedicaidAKPFDPaymentTiming.USE_SCHEDULE
    entity = Person
    label = "Timing of the Alaska dividend with energy relief for Medicaid"
    documentation = (
        "For a dividend paid with taxable Alaska energy relief, indicate "
        "whether the person received the combined payment in the month "
        "Medicaid assesses. When omitted, compare the assessment month with "
        "Alaska's scheduled distribution month if both are available. "
        "Use UNKNOWN when the receipt month cannot be estimated."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)(1)",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-509-0375",
    )

    def formula(person, period, parameters):
        income_month = person("medicaid_ak_pfd_income_month", period)
        payment_month = parameters(period).gov.states.ak.dor.combined_pfd_payment_month
        has_relief = one_time_energy_relief(person, period, parameters) > 0
        known_months = (
            has_relief
            & (income_month >= 1)
            & (income_month <= MONTHS_IN_YEAR)
            & (payment_month > 0)
        )
        return select(
            [
                known_months & scheduled_relief_month(person, period, parameters),
                known_months,
            ],
            [
                MedicaidAKPFDPaymentTiming.INCOME_MONTH,
                MedicaidAKPFDPaymentTiming.OTHER_MONTH,
            ],
            default=MedicaidAKPFDPaymentTiming.UNKNOWN,
        )
