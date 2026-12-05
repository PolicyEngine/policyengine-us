from policyengine_us.model_api import *


class mn_medicaid_ltss_work_related_expenses(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS disabled resident work expenses"
    documentation = (
        "Monthly mandatory payroll taxes and work-related transportation or "
        "employment expenses deductible alongside the $80 disabled work "
        "allowance under Minn. Stat. § 256B.36 and MN DHS EPM 2.4.2.5.1."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.0575",)
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
