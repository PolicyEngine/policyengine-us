from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_left_out_by_age_or_status import (
    _dependent_at_home,
)


def _pregnant_without_child_in_case(person, period):
    """Members whose pregnancy makes the case a one-person household."""
    year = period.this_year
    member = person("ok_tanf_is_assistance_unit_member", period)
    pregnant = member & person("is_pregnant", year)
    dependent = _dependent_at_home(person, year)
    child = person("ok_tanf_is_dependent_child", period) | dependent
    # A pregnant minor on her own is nobody's child here. A pregnant dependent
    # beside another member stays a child in that member's case.
    child_in_case = member & child & ~(pregnant & ~dependent)
    alone = person.spm_unit.sum(member) == 1
    return pregnant & (~person.spm_unit.any(child_in_case) | alone)


class ok_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Oklahoma TANF assistance unit size"
    documentation = (
        "The number of members of the case. From July 2023 a pregnant "
        "recipient without another child in the case counts as one person."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        # OAC 340:10-3-59(e)
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-59",
        # PDF pages 22-23 and 41
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=22",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        member = spm_unit.members("ok_tanf_is_assistance_unit_member", period)
        return spm_unit("spm_unit_size", period) - spm_unit.sum(~member)

    def formula_2023_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        size = spm_unit("spm_unit_size", period) - spm_unit.sum(~member)
        pregnancy_only = spm_unit.any(_pregnant_without_child_in_case(person, period))
        return where(pregnancy_only, 1, size)
