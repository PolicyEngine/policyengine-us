from policyengine_us.model_api import *


class sc_ccap_covered_child(Variable):
    value_type = bool
    entity = Person
    label = "Child is covered by a South Carolina CCAP eligibility pathway"
    definition_period = MONTH
    defined_for = "sc_ccap_eligible_child"
    # PDF pages 85, 87, 89, 94 and 96.
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=85"
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        asset_eligible = unit("is_ccdf_asset_eligible", period.this_year)
        income_eligible = unit("sc_ccap_income_eligible", period)
        activity_eligible = unit("sc_ccap_activity_eligible", period)
        protective = unit("sc_ccap_protective_services", period)
        family_path = income_eligible & (activity_eligible | protective)
        foster = person("is_in_foster_care", period)
        foster_income_eligible = person("sc_ccap_foster_income_eligible", period)
        cps = person("sc_ccap_open_cps_case", period)
        head_start = person("is_enrolled_in_head_start", period.this_year)
        return asset_eligible & (
            where(foster, foster_income_eligible, family_path) | cps | head_start
        )
