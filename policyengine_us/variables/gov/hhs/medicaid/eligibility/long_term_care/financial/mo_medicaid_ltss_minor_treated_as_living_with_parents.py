from policyengine_us.model_api import *


class mo_medicaid_ltss_minor_treated_as_living_with_parents(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "Missouri Medicaid LTSS minor treated as living with parents (<= 30-day stay)"
    )
    documentation = (
        "Whether a Missouri disabled minor under age 18 entering a nursing "
        "facility or ICF/IID meets the definition of living with his or her "
        "parents (expected to remain in the facility for 30 days or less) "
        "under MO DSS MHABD Manual § 0815.065.00, triggering parental income "
        "and resource deeming (§ 0805.020.15). When true for an applicant "
        "under age 18, the institutional screen fails closed as UNMODELED."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-065-00/",
    )
    default_value = False

    def formula(person, period, parameters):
        return False
