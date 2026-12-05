from policyengine_us.model_api import *


class il_medicaid_ltss_is_redetermination_or_reapplication(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Medicaid LTSS redetermination or reapplication month"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when the evaluation month is a redetermination or reapplication "
        "in Illinois, resetting any prior resource-spenddown used-resource "
        "disregard carried forward under 89 Ill. Adm. Code § 120.384(c). "
        "Resets to False in unspecified months."
    )
    reference = ("https://www.ilga.gov/agencies/JCAR/EntirePart?titlepart=08900120",)

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
