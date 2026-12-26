from policyengine_us.model_api import *


class ne_liheap_income_share(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of a member's income that Nebraska LIHEAP counts"
    defined_for = StateCode.NE
    reference = (
        # 475 NAC 3-002.06(A)-(B), text in effect for FY2026 (pages 47-48).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=47",
        # Same section, text in effect from July 28, 2026 (pages 39-40).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=39",
    )

    def formula(person, period, parameters):
        # 475 NAC 3-002.06(A)-(B), incorporated by 476 NAC 2-002.01:
        # prorate excluded members' countable income across all members and
        # retain the eligible members' shares. Eligible members count in full.
        included = person("is_snap_immigration_status_eligible", period.first_month)
        size = person.spm_unit("ne_liheap_household_size", period)
        fraction = size / max_(person.spm_unit("spm_unit_size", period), 1)
        return where(included, 1, fraction)
