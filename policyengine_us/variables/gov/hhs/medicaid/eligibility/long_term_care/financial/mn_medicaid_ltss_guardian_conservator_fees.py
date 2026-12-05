from policyengine_us.model_api import *


class mn_medicaid_ltss_guardian_conservator_fees(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS guardianship or conservatorship fees"
    documentation = (
        "Monthly court-approved guardianship or conservatorship fees billed "
        "to an institutionalized Minnesota resident, deductible up to the "
        "lesser of 5% of gross monthly income or $100/month under Minn. Stat. "
        "§ 256B.0575 subd. 1(a)(3)."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.0575",)
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
