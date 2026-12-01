from policyengine_us.model_api import *


class wa_tanf_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF gross earned income after student exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/rcw/default.aspx?cite=74.08A.230",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2025_10_26(spm_unit, period, parameters):
        people = spm_unit.members
        year = period.this_year
        minor_student = (
            people("is_child", year)
            & people("is_in_secondary_school", year)
            & people("is_full_time_student", year)
        )
        earnings = people("tanf_gross_earned_income", period)
        return spm_unit.sum(where(minor_student, 0, earnings))
