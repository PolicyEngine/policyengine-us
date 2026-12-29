from policyengine_us.model_api import *


class NDTANFParentPayment(Enum):
    NOT_STATED = "Not stated"
    YES = "The named parent paid for care"


class nd_tanf_parent_paid_for_care(Variable):
    value_type = Enum
    possible_values = NDTANFParentPayment
    default_value = NDTANFParentPayment.NOT_STATED
    entity = SPMUnit
    label = "Named parent paid for North Dakota TANF work-related care"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )
    documentation = (
        "Enter YES for the month if the employed parent named by the child's "
        "IDs paid the verified cost, with both spouses working. CCAP nonpayment "
        "alone does not identify the payer. Before April 2026 the model lacks "
        "historical CCAP caps and deducts nothing even with confirmation."
    )

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
