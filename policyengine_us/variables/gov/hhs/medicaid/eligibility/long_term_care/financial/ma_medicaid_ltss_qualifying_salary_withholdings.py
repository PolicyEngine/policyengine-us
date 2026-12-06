from policyengine_us.model_api import *


class ma_medicaid_ltss_qualifying_salary_withholdings(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts Medicaid LTSS qualifying monthly salary withholdings"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly override for mandatory qualifying salary withholdings "
        "deducted from earned income under 130 CMR 520.014(A) (federal and "
        "state income tax withholdings, FICA/Medicare payroll taxes, mandatory "
        "retirement contributions, and union dues). When omitted (-1), "
        "Massachusetts automatically deducts statutory employee FICA payroll "
        "taxes (6.2% OASDI up to the annual wage cap, 1.45% Medicare, plus "
        "0.9% Additional Medicare Tax withholding above the $200,000 YTD "
        "same-employer threshold under 26 U.S.C. § 3102(f)) on monthly "
        "employer wages (excluding self-employment income), rounding OASDI "
        "and Medicare components to the cent assuming a single payroll event "
        "per month under 26 C.F.R. § 31.3102-1 and IRS Publication 15; "
        "supply this override explicitly when multi-paycheck rounding or "
        "income-tax/union/retirement withholdings differ."
    )
    reference = "https://www.sec.state.ma.us/reg_pub/pdf/100/130520.pdf#page=19"

    def formula(person, period, parameters):
        # Formula prevents a one-month input from carrying into later months.
        return -1
