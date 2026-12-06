from policyengine_us.model_api import *


class MedicaidAKPFDPaymentTiming(Enum):
    UNKNOWN = "Receipt month unknown"
    INCOME_MONTH = "Received in the Medicaid income month"
    OTHER_MONTH = "Received in another month"


class medicaid_ak_pfd_payment_timing(Variable):
    value_type = Enum
    possible_values = MedicaidAKPFDPaymentTiming
    default_value = MedicaidAKPFDPaymentTiming.UNKNOWN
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
        dor = parameters(period).gov.states.ak.dor
        has_relief = max_(0, person("taxable_ak_energy_relief", period)) > 0
        payment_month = where(
            has_relief, dor.combined_pfd_payment_month, dor.pfd_payment_month
        )
        known_months = (
            (income_month >= 1) & (income_month <= MONTHS_IN_YEAR) & (payment_month > 0)
        )
        return select(
            [known_months & (income_month == payment_month), known_months],
            [
                MedicaidAKPFDPaymentTiming.INCOME_MONTH,
                MedicaidAKPFDPaymentTiming.OTHER_MONTH,
            ],
            default=MedicaidAKPFDPaymentTiming.UNKNOWN,
        )
