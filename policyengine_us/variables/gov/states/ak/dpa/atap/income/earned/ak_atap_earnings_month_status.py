from policyengine_us.model_api import *


class AKATAPEarningsMonthStatus(Enum):
    UNREPORTED = "No exceptional circumstance reported"
    BELOW_MINIMUM_PAYMENT = "Eligible, with a payment below $10"
    PAYMENT_REFUSED = "Otherwise eligible; payment refused"
    DEDUCTION_DENIED = "Earned income deduction denied"
    PENALTY = "Penalty under 7 AAC 45.980"
    SUSPENDED = "ATAP suspended"
    INELIGIBLE = "Ineligible for ATAP"


class ak_atap_earnings_month_status(Variable):
    value_type = Enum
    possible_values = AKATAPEarningsMonthStatus
    default_value = AKATAPEarningsMonthStatus.UNREPORTED
    entity = Person
    label = "Alaska ATAP earnings month status"
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    documentation = (
        "Case history under 7 AAC 45.480(c)–(d). Below-minimum payments, "
        "refusals while otherwise eligible, deduction denials and penalties "
        "under 7 AAC 45.980 count if the person earned income. Suspensions "
        "and ineligible months do not count."
    )
