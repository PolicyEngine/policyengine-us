from policyengine_us.model_api import *


class nv_tanf_standard_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Nevada TANF unit size for the need and payment standards"
    documentation = (
        "Members whose immigration_status doesn't qualify are left out. False for "
        "is_citizen_or_legal_immigrant alone leaves nobody out: once anybody enters "
        "that variable, the engine stores false for everybody who left it blank "
        "(PolicyEngine/policyengine-core#810)."
    )
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/Chapter_A_1000_12-15-15.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a_1000.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3",
    )
    # No defined_for: it would give units in other states a size of zero, and the
    # standards tables, which are read for every unit, start at size one.

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2015_05_01(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        # The list at month end includes a status added during the month: residents
        # under a Compact of Free Association from March 2024 (Pub. L. 118-42).
        p = parameters(period.stop).gov.dhs.immigration
        status = person("immigration_status", year)
        meets_requirement = (
            person("is_citizen_or_legal_immigrant", year)
            | (status == status.possible_values.CITIZEN)
            | np.isin(status.decode_to_str(), p.qualified_noncitizen_status)
        )
        # A-630.1.2: the income of members who don't meet the citizenship
        # requirement counts in full, but their needs are not included.
        size = spm_unit("spm_unit_size", year) - spm_unit.sum(~meets_requirement)
        # The standards tables start at size one.
        return max_(size, 1)
