from policyengine_us.model_api import *


class nv_tanf_standard_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Nevada TANF unit size for the need and payment standards"
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/Chapter_A_1000_12-15-15.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a_1000.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2015_05_01(spm_unit, period, parameters):
        year = period.this_year
        # A-630.1.2: the income of members who don't meet the citizenship
        # requirement counts in full, but their needs are not included.
        excluded = ~spm_unit.members("is_citizen_or_legal_immigrant", year)
        size = spm_unit("spm_unit_size", year) - spm_unit.sum(excluded)
        # The standards tables start at size one.
        return max_(size, 1)
