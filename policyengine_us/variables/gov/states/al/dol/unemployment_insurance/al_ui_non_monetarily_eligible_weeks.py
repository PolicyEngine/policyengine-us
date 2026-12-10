from policyengine_us.model_api import *


class al_ui_non_monetarily_eligible_weeks(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI weeks meeting non-monetary eligibility requirements"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.AL
    default_value = -1
    reference = (
        # Ala. Code § 25-4-77, as amended by 2022 SB 224 (PDF pages 2-6).
        "https://alison.legislature.state.al.us/files/pdf/SearchableInstruments/2022RS/PrintFiles/SB224-Enr.pdf#page=2",
        "https://alaleg.gov/code-of-alabama?section=25-4-78",
        # PDF pages 9-11.
        "https://labor.alabama.gov/docs/guides/uc_brr.pdf#page=9",
    )
    documentation = (
        "Optional count of claimed weeks satisfying the non-monetary "
        "eligibility conditions (including the eligible waiting week), after "
        "accounting for disqualifications and exceptions such as approved "
        "training or jury duty. Set to -1 (default) to assume all "
        "weeks_unemployed meet these conditions."
    )
