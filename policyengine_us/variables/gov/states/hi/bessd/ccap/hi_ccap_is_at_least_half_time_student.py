from policyengine_us.model_api import *


class hi_ccap_is_at_least_half_time_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.HI
    label = "Hawaii CCAP student enrolled at least half time"
    documentation = (
        "Enter true for at least half-time enrollment, including qualifying "
        "school breaks. The earnings exclusion also counts full-time students "
        "automatically. A dependent minor parent enrolled at least half time "
        "is also taken to attend, as the activity test requires."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=30",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=24",
    )
