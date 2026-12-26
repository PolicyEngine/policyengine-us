from policyengine_us.model_api import *


class in_eap_separate_household(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "SPM unit is an Indiana EAP household of its own"
    defined_for = StateCode.IN
    reference = (
        # Section 3.3 (page 21).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=21",
        # Sections 3.2-3.3 (pages 23-25).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        # Sections 3.2-3.3 (pages 21-23).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=21",
    )

    def formula(spm_unit, period, parameters):
        # Section 3.2 makes everyone in the residence one household. The PY2025 manual
        # counts roommates but not boarders, and the inputs cannot tell the two apart, so
        # through PY2025 each SPM unit stands alone.
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        # Section 3.3 leaves out foster children and gives no age. A youth aged 18 or over
        # in foster care who has an SPM unit alone in someone else's home can be a foster
        # child or a roommate. That unit stands alone until an input tells the two apart.
        person = spm_unit.members
        adult = person("age", period) >= p.adult_age
        foster = person("is_in_foster_care", period.first_month)
        foster_youth_unit = spm_unit.all(foster) & spm_unit.any(adult)
        hosted = spm_unit.household.any(adult & ~foster)
        return (not p.boarder_counted) | (foster_youth_unit & hosted)
