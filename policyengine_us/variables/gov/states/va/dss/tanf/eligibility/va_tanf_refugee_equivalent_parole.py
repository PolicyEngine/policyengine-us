from policyengine_us.model_api import *


class va_tanf_refugee_equivalent_parole(Variable):
    value_type = bool
    entity = Person
    label = "Has refugee-equivalent parole for Virginia TANF this month"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Supply only for months of federal refugee-equivalent benefit coverage "
        "during parole, including qualifying Ukrainian parolees under section "
        "401 and qualifying Afghan parolees under section 2502. Check the "
        "applicable admission window, family provisions and term of parole. "
        "For principal Ukrainian parolees the admission window runs from "
        "February 24, 2022 through September 30, 2024. Ordinary parole does "
        "not qualify. Supply false for months outside the covered term."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-117publ128/html/PLAW-117publ128.htm",
        "https://acf.gov/sites/default/files/documents/ofa/ACF-OFA-PI-24-03.pdf",
        "https://www.congress.gov/117/plaws/publ43/PLAW-117publ43.pdf#page=35",
    )
