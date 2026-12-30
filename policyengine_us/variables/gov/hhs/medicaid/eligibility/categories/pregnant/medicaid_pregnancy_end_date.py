from policyengine_us.model_api import *


class medicaid_pregnancy_end_date(Variable):
    value_type = date
    entity = Person
    label = "Last day of the pregnancy for Medicaid continuation"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_5",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=3",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=18",
    )
    documentation = "Report the date of the pregnancy ending on or before the January assessment. For an episode ending during the modeling year use reported monthly categories. A date takes precedence over the January day count."
