from policyengine_us.model_api import *


class md_medicaid_ltss_residential_maintenance_allowance(Variable):
    value_type = float
    entity = Person
    label = "Maryland single-person residential maintenance allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly residential maintenance allowance deducted for a single "
        "institutionalized applicant with no community spouse (or unmarried "
        "child under 21 at home) certified to return home within 6 months "
        "under COMAR 10.09.24.10D(2)(e), capped at Maryland's 1-person "
        "Medically Needy Income Level ($350/month under COMAR 10.09.24.07L "
        "Schedule MA-1). A monthly formula resets this input to 0 in "
        "unspecified months."
    )
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.07",
    )

    def formula(person, period, parameters):
        return 0
