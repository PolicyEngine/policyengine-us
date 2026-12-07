from policyengine_us.model_api import *


class mn_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS family allocation"
    documentation = (
        "Monthly dependent family member income allocation deducted in "
        "Minnesota institutional LTSS budgeting under Minn. Stat. § 256B.0575 "
        "subd. 1(a)(6) and MN DHS EPM 2.4.2.5.1."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.0575",)
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
