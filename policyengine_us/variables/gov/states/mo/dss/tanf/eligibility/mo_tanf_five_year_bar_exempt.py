from policyengine_us.model_api import *


class mo_tanf_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from Missouri Temporary Assistance's five-year waiting period"
    definition_period = MONTH
    documentation = (
        "Set for a qualified immigrant with an exception that the model cannot "
        "infer: presence in the United States before August 22, 1996, active "
        "duty or veteran status (including a qualifying spouse, surviving "
        "spouse or dependent child), Amerasian immigrant status, a lawful "
        "permanent resident who first held a status without a wait, or an "
        "American Indian born in Canada with at least one-half American "
        "Indian blood. Enter immigration_status as LEGAL_PERMANENT_RESIDENT "
        "for the last three."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-15/",
    )
    defined_for = StateCode.MO
