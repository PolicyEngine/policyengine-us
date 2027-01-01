from policyengine_us.model_api import *


class WAWCCCDayType(Enum):
    HALF_DAY = "Half Day"
    PARTIAL_DAY = "Partial Day"
    FULL_DAY = "Full Day"


class wa_wccc_day_type(Variable):
    value_type = Enum
    entity = Person
    possible_values = WAWCCCDayType
    default_value = WAWCCCDayType.FULL_DAY
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Washington WCCC daily billing unit type"
    documentation = (
        "The kind of day the child is in care. Without an authorized count, the "
        "model assumes the full-time package: 23 full days or 30 half days a "
        "month at a center, 17 partial days and five full days for a school-age "
        "child in a family home, 230 hours or 115 hours with a relative. A "
        "family with less or more care enters its authorized count. If a "
        "parent's entered work hours come to less than 110 a month, the "
        "full-time package for half and partial days doesn't apply, and the "
        "entered days of care count."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"
    # Per WAC 110-15-0190(7): FULL_DAY = at least 5 hours of care, HALF_DAY
    # = under 5 hours, PARTIAL_DAY = under 5 hours with care before AND
    # after school. We assume full-day care at the moment; the variable
    # accepts user override. Centers do not have a PARTIAL_DAY rate per
    # WAC 110-15-0200; PARTIAL_DAY for centers is treated as HALF_DAY in
    # the reimbursement calculation.
