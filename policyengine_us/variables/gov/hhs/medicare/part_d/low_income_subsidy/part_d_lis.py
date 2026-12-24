from policyengine_us.model_api import *


class part_d_lis(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part D low-income subsidy"
    documentation = (
        "Value of Extra Help: the Medicare Trustees' average subsidy payment "
        "per subsidy enrollee, including institutionalized beneficiaries. "
        "CBO also assigns an average, after removing institutionalized "
        "enrollees and their subsidy payments. This model determines "
        "enrollment using Medicare and the Extra Help eligibility and "
        "take-up rules. For an application-based first award with a reported "
        "application month, assign one-twelfth of the annual average for "
        "each month from application through December. Annual deeming and "
        "carryover use the full-year average."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partD-subpart2-sec1395w-114.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        "https://www.cbo.gov/system/files/2026-01/61910-DOHI-health.pdf#page=27",
        # PDF pages 46, 52
        "https://www.cbo.gov/system/files/2018-07/54234-workingpaper.pdf#page=46",
        "https://www.cms.gov/oact/tr/2026#page=158",
    )
    defined_for = "part_d_lis_enrolled"

    def formula_2006(person, period, parameters):
        p = parameters(period).calibration.gov.hhs.medicare.part_d
        annual_value = p.low_income_subsidy_per_recipient
        application_month = np.clip(
            person("part_d_lis_application_month", period), 1, 12
        )
        if not (application_month > 1).any():
            return person.filled_array(annual_value)

        automatic = person("part_d_lis_automatic_enrollment", period)
        carryover = person("part_d_lis_deemed_in_second_half", period.last_year)
        months = where(automatic | carryover, MONTHS_IN_YEAR, 13 - application_month)
        return annual_value * months / MONTHS_IN_YEAR
