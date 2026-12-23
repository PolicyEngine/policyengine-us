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
        "take-up rules. Assign one-twelfth of the annual average for each "
        "covered month through December. An award by application begins in "
        "the reported application month, or January when none is reported. "
        "A dated automatic award begins with the first qualifying month, "
        "unless an award by application that passes take-up and both means "
        "tests begins earlier. Prior-year carryover covers the full year."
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
        # An unreported application month (zero) stands for January.
        application_month = np.clip(
            person("part_d_lis_application_month", period), 1, MONTHS_IN_YEAR
        )
        automatic = person("part_d_lis_automatic_enrollment", period)
        first_month = application_month
        if automatic.any():
            deemed_month = np.clip(
                person("part_d_lis_first_deemed_month", period), 1, MONTHS_IN_YEAR
            )
            first_month = where(automatic, deemed_month, application_month)
            # Deemed status is a minimum period, so a later deeming month
            # does not shorten an award by application.
            earlier = automatic & (application_month < deemed_month)
            if earlier.any():
                applied = (
                    person("takes_up_part_d_lis_if_eligible", period)
                    & person("part_d_lis_income_eligible", period)
                    & person("part_d_lis_resource_eligible", period)
                )
                first_month = where(earlier & applied, application_month, first_month)
        if (first_month > 1).any():
            carryover = person("part_d_lis_deemed_in_second_half", period.last_year)
            first_month = where(carryover, 1, first_month)
        return annual_value * (MONTHS_IN_YEAR + 1 - first_month) / MONTHS_IN_YEAR
