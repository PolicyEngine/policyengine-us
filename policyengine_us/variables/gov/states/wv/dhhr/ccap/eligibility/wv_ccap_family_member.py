from policyengine_us.model_api import *


class wv_ccap_family_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Member of the West Virginia CCAP family"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = (
        "https://bfa.wv.gov/media/6766/download?inline#page=29",
        "https://bfa.wv.gov/media/6766/download?inline#page=56",
    )

    def formula_2024_10_01(person, period, parameters):
        days = person("childcare_attending_days_per_month", period.this_year)
        in_care = person("wv_ccap_eligible_child", period) & (days > 0)
        foster = person("is_in_foster_care", period)
        unit = person.spm_unit
        foster_only = unit.any(in_care) & ~unit.any(in_care & ~foster)
        return where(foster_only, in_care, ~person("wv_ccap_is_relative", period))
