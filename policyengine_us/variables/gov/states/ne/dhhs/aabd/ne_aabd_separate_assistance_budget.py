from policyengine_us.model_api import *


class NEAABDAssistanceBudget(Enum):
    INFER = "Use separate ADC unit, if present"
    RECIPIENT = "Needs included in ADC or Refugee Resettlement assistance"
    PAYEE_ONLY = "Only a payee for another recipient"


class ne_aabd_separate_assistance_budget(Variable):
    value_type = Enum
    entity = Person
    label = "Nebraska AABD separate assistance budget status"
    definition_period = MONTH
    defined_for = StateCode.NE
    possible_values = NEAABDAssistanceBudget
    default_value = NEAABDAssistanceBudget.INFER
    documentation = (
        "Under 469 NAC 3-004.02(B)(iv)(3), enter RECIPIENT on the person "
        "whose needs are in an ADC or Refugee Resettlement grant. Use PAYEE_ONLY "
        "for a spouse receiving a grant solely for a child. Only RECIPIENT "
        "removes that spouse's unused income from this budget. Without a report, "
        "infer receipt only for a spouse in a separate SPM unit with ADC."
    )
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=130",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=10",
    )
