from policyengine_us.model_api import *


class ma_eaedc_caretaker_custody_eligible(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Dependent child's caretaker meets the EAEDC custody requirement"
    definition_period = MONTH
    # PDF pages 114–115
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114"
    documentation = (
        "Enter false for a child for whom the caretaker has neither custody "
        "nor guardianship nor good cause and whose six months to verify are "
        "over. Without an entry the model takes the rule as met."
    )
    defined_for = StateCode.MA


class EAEDCCustodyStatus(Enum):
    UNSPECIFIED = "Use the reported custody determination"
    PENDING = "Providing proof within the first six months of application"
    GOOD_CAUSE = "Good cause for lack of custody or guardianship"
    DENIED = "Custody requirement failed without good cause"


class ma_eaedc_caretaker_custody_status(Variable):
    value_type = Enum
    possible_values = EAEDCCustodyStatus
    default_value = EAEDCCustodyStatus.UNSPECIFIED
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Massachusetts EAEDC caretaker custody verification status for this child"
    documentation = (
        "Report PENDING only during the initial six-month verification period. "
        "Once proof is due, report DENIED if neither proof nor good cause exists."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/RelBenefits_Services/GoodCause_CaretakerFam.htm",
    )
