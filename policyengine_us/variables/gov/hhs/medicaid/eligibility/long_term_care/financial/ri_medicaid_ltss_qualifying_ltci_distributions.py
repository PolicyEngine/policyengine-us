from policyengine_us.model_api import *


class ri_medicaid_ltss_qualifying_ltci_distributions(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island qualifying long-term care insurance distributions"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly distributions from a qualifying licensed/certified or "
        "Qualified Long-Term Care Insurance Partnership (QLTCIP) policy used "
        "to pay for long-term services and supports, excluded from income "
        "for Rhode Island Medicaid LTSS financial eligibility under "
        "210-RICR-50-00-6 § 6.4(F). A monthly formula resets this input to 0 "
        "in unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-6"

    def formula(person, period, parameters):
        return 0
