from policyengine_us.model_api import *


class ok_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Oklahoma TANF assistance unit size"
    reference = (
        # OAC 340:10-3-56(a) and 340:10-3-59(e), PDF pages 22-23 and 41.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=22",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        members = spm_unit.members
        adult = members("ok_tanf_is_payable_adult", period)
        child = (
            members("ok_tanf_is_dependent_child", period)
            & members("is_citizen_or_legal_immigrant", period.this_year)
            & ~members("ok_tanf_receives_ssi", period)
            & ~adult
        )
        pregnant = members("is_pregnant", period.this_year) & adult
        pregnancy_only = spm_unit.any(pregnant) & ~spm_unit.any(child)
        return where(pregnancy_only, 1, spm_unit.sum(adult | child))
