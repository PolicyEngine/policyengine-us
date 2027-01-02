from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
)


class de_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Delaware TANF assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.DE
    # DSSM 3028.1 and 3028.2
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
    )

    def formula(spm_unit, period, parameters):
        # Subtract from the family size, so that an entered size still counts.
        is_member = is_unit_member(spm_unit.members, period, parameters)
        return spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(~is_member)
