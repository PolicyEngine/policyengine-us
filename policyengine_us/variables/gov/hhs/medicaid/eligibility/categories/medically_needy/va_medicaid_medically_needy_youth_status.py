from policyengine_us.model_api import *


class VAMedicallyNeedyYouthStatus(Enum):
    NONE = "No qualifying placement or agreement"
    FOSTER_CARE = "Non-IV-E foster care or qualifying pre-adoptive placement"
    JUVENILE_JUSTICE = "Qualifying Department of Juvenile Justice placement"
    ADOPTION_ASSISTANCE = "Non-IV-E adoption assistance after an adoption order"
    SPECIAL_NEEDS_ADOPTION = (
        "Adoption assistance meeting the special medical needs criteria"
    )
    TEMPORARY_ICF = "Temporary intermediate care facility stay"
    INSTITUTIONAL_ICF = "Institutional intermediate care facility stay"


class va_medicaid_medically_needy_youth_status(Variable):
    entity = Person
    value_type = Enum
    possible_values = VAMedicallyNeedyYouthStatus
    default_value = VAMedicallyNeedyYouthStatus.NONE
    definition_period = MONTH
    defined_for = StateCode.VA
    label = "Virginia medically needy youth placement or adoption assistance"
    documentation = (
        "Report the verified classification for each qualifying month, including "
        "placement and agreement conditions under M0330.804 or M0330.805. "
        "For an intermediate care facility, report institutional status under "
        "M1410.010. ICF/IID residents can qualify for other Medicaid services "
        "even when medically needy coverage excludes the facility service."
    )
    reference = (
        "https://law.lis.virginia.gov/admincode/title12/agency30/chapter30/section30/",
        # PDF pages 199-204
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=199",
        # PDF pages 47-50
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=47",
    )

    def formula(person, period, parameters):
        status = VAMedicallyNeedyYouthStatus
        return select(
            [person("va_medicaid_ltss_is_icf_iid", period)],
            [status.INSTITUTIONAL_ICF],
            default=status.NONE,
        )


def va_youth_budget(person, period, parameters):
    """Return the special youth group and the subset with a unit of one."""
    placement = person("va_medicaid_medically_needy_youth_status", period)
    status = placement.possible_values
    reported = placement != status.NONE
    if not reported.any():
        return reported, reported
    p = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.VA
    age = person("monthly_age", period)
    birthday = person("social_security_birth_month", period.this_year)
    # M0330.804(B) includes the month of the 21st birthday.
    young = (age < p.special_youth_age_limit) | (
        (age == p.special_youth_age_limit) & (birthday >= period.start.month)
    )
    eligible = reported & young
    # M0520.701–704. A final or interlocutory adoption order ordinarily
    # brings the child into the adoptive family unit. Special medical
    # needs adoption assistance retains the separate unit.
    separate = (
        eligible
        & (placement != status.ADOPTION_ASSISTANCE)
        & (placement != status.TEMPORARY_ICF)
    )
    return eligible, separate
