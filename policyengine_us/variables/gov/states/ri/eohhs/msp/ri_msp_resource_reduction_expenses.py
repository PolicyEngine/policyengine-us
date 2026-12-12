from policyengine_us.model_api import *


class ri_msp_resource_reduction_expenses(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.RI
    label = (
        "Rhode Island Medicare Premium Payment Program resource reduction expenditures"
    )
    documentation = (
        "Qualifying expenses paid from this person's countable month-start resources "
        "during the eligibility month. Include allowable unreimbursable health care, "
        "eligible home health care at Medicaid rates, assessed taxes, court-approved "
        "guardianship costs, and legal fees to access or dispose of resources. "
        "Enter each payment once, for the person whose assets paid it."
    )
    reference = (
        "https://rules.sos.ri.gov/regulations/part/210-40-00-3",
        "https://www.medicaid.gov/medicaid/spa/downloads/RI-26-0003.pdf#page=11",
    )

    def formula(person, period, parameters):
        return 0
