from policyengine_us.model_api import *


class in_ccdf_voucher_share(Variable):
    value_type = float
    entity = Person
    unit = "/1"
    label = "Share of the full-time Indiana CCDF ceiling the child's voucher pays"
    documentation = (
        "Indiana pays part-time vouchers at half of the full-time ceiling. The "
        "formula takes three or more days of care a week as full-time, fewer as "
        "part-time, and a child with no days entered as full-time. Enter 1 for "
        "a child who attends two days on a full-time voucher."
    )
    definition_period = MONTH
    default_value = 1
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/dA/1880c0b8ba/October2025WebinarPBE.pdf#page=3",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=36",
    )

    def formula_2025_10_12(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        days_per_week = person("childcare_days_per_week", period.this_year)
        return where(days_per_week > 0, p.voucher_share.calc(days_per_week), 1)
