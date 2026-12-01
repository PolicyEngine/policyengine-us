from policyengine_us.model_api import *


class va_tanf_earned_income_before_deductions(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF earned income after the student disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # 22VAC40-295-50(D)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
        # TANF Transmittal 75, Section 305.1 A.1.d
        "https://townhall.virginia.gov/L/GetFile.cfm?File=C%3A%2FTownHall%2Fdocroot%2FGuidanceDocs_Proposed%2F765%2FGDoc_DSS_6272_20220906.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2004_09(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        age_limit = parameters(
            period
        ).gov.states.va.dss.tanf.income.student_earnings_age_limit
        # Secondary school enrollment represents qualifying attendance and
        # full-time status at age 18.
        disregard = (
            (person("age", year) < age_limit)
            & person("is_in_secondary_school", year)
            & person("is_tax_unit_dependent", year)
            & ~person("is_household_head", year)
        )
        earnings = person("tanf_gross_earned_income", period)
        return spm_unit.sum(where(disregard, 0, earnings))
