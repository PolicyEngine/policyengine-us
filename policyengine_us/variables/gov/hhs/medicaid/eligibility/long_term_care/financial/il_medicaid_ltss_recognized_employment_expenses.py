from policyengine_us.model_api import *


class il_medicaid_ltss_recognized_employment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Illinois Medicaid LTSS recognized employment expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Monthly recognized employment expenses exempt under 89 Ill. Adm. Code "
        "§ 120.370(a) and IDHS PM 15-04-04 Step 1 for Illinois MANG(AABD) "
        "institutional applicants with earned income (such as actual payroll "
        "withholding, mandatory union dues, required uniforms, or work "
        "transportation, in addition to disability-related work expenses "
        "reported in medicaid_ltss_impairment_related_work_expenses). Resets "
        "to 0 in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.370",
        "https://www.dhs.state.il.us/page.aspx?item=16402",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
