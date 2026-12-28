from policyengine_us.model_api import *


class mo_tanf_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        # Assistance unit members' income counts, and so does that of a parent
        # excluded for immigration status (DSS Manual 0210.005.10). Student
        # children's and student teen parents' earnings are exempt (DSS Manual
        # 0210.015.35.10 and 0210.015.35.15).
        person = spm_unit.members
        member = person("mo_tanf_is_income_budget_member", period)
        exempt = person("is_mo_tanf_earned_income_exempt", period)
        earned = person("mo_tanf_gross_earned_income_person", period)
        return spm_unit.sum(earned * member * ~exempt)
