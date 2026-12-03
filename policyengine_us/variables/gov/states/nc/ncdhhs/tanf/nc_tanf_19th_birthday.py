from policyengine_us.model_api import *


class nc_tanf_19th_birthday(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    label = "Date of the Work First student's 19th birthday"
    documentation = (
        "Optional date for applying the graduation deadline and birthday month."
    )
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"
