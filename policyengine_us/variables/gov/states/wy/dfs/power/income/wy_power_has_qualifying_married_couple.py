from policyengine_us.model_api import *


class wy_power_has_qualifying_married_couple(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER unit includes both spouses"
    definition_period = MONTH
    reference = "https://wyoleg.gov/statutes/compress/title42.pdf#page=10"
    documentation = (
        "W.S. 42-2-103(e)(iv) allows spouses in the same assistance unit "
        "to pool the disregard. Spouses on separate tax returns count as "
        "unmarried unless they share a two-person marital unit or "
        "wy_power_has_qualifying_married_couple is set to true."
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        spouse = person("ssi_co_resident_spouse_index", period.this_year)
        unit = spm_unit.members_entity_id
        # A spouse on SSI is outside the assistance unit (Section 507).
        member = person("wy_power_unit_member", period)
        return spm_unit.any(
            member & (spouse >= 0) & (unit[spouse] == unit) & member[spouse]
        )
