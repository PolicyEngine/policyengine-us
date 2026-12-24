from policyengine_us.model_api import *


class ar_tea_has_protected_ssi_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA protected SSI-related Medicaid status"
    documentation = (
        "Whether the person has one of the protected SSI-related Medicaid "
        "statuses in 20 CAR § 502-506(a)(1) this month. The model's Medicaid "
        "categories do not tell these statuses apart, so enter it directly."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52668&subChapterID=230&subPartID=7993&titleID=20"
