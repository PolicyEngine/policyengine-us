from policyengine_us.model_api import *


class NDTANFCCAPPayment(Enum):
    NOT_STATED = "Not stated"
    PAYS = "Yes, CCAP pays all or part of it"
    PAYS_NOTHING = "No, CCAP pays nothing"


class nd_tanf_ccap_pays_for_care(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = NDTANFCCAPPayment
    default_value = NDTANFCCAPPayment.NOT_STATED
    label = "Whether CCAP pays for the North Dakota TANF family's child care"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm"
    documentation = (
        "Whether the Child Care Assistance Program (CCAP) pays any part of the "
        "family's child care for this month. With PAYS, no cost comes off for "
        "TANF. With PAYS_NOTHING, the cost in nd_tanf_work_child_care_expenses "
        "comes off, and the model counts no CCAP benefit for the month. Without "
        "an answer, the modeled CCAP benefit (nd_ccap) decides. An answer for a "
        "month holds for that month only. But beside an answer for the year, it "
        "also holds for the later months of that year, so if the answer changes "
        "during the year, give one for each month. An answer doesn't affect "
        "another family in the run."
    )

    # Core carries an entry over to later months unless this method is defined.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
