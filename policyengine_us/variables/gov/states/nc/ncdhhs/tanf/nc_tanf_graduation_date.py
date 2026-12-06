from policyengine_us.model_api import *


class nc_tanf_graduation_date(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    label = "Actual Work First high school graduation date"
    documentation = "Date the student graduated. Supply it in every modeled year in which it determines continuation."
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"
