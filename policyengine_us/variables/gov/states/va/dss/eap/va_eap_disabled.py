from policyengine_us.model_api import *


class va_eap_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Disabled under Virginia EAP"
    documentation = "Person with a disability, a Social Security disability benefit, SSI received on the basis of disability, or a 100% service-connected Veterans Administration disability. Railroad Retirement disability and Medicaid certification of permanent and total disability are covered only through is_disabled. Households apply for fuel assistance in October or November before the benefit year, so last fall counts if va_eap_last_fall_known is true. Otherwise October of the benefit year stands in."
    reference = (
        # PDF pages 14-15, 31, 52
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=14",
        # Fuel assistance for federal fiscal year 2026: applications from
        # October 14 to November 14, 2025.
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=4",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section10/",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        disabled = va_eap_disability_test(person, va_eap_october(period))
        last_fall_known = person.spm_unit("va_eap_last_fall_known", period)
        if not last_fall_known.any():
            return disabled
        last_october = va_eap_october(period.last_year)
        return where(
            last_fall_known,
            va_eap_disability_test(person, last_october),
            disabled,
        )


# Manual chapter A.9 (PDF pages 14-15): fuel assistance applications run from
# "the second Tuesday in October until the second Friday in November" and
# cooling assistance applications "from June 15 through August 15". The state
# pays the amount of the bill and denies an account with a balance of zero (J.6
# and J.7.g, PDF pages 123 and 128). Without a positive reported bill, an August
# SSI start alone leaves insufficient evidence of an unpaid bill by August 15.
COOLING_MONTHS = (6, 7)


def va_eap_october(year):
    return year.first_month.offset(9)


def va_eap_cooling_months(period):
    return [period.first_month.offset(m - 1) for m in COOLING_MONTHS]


def va_eap_ssi(person, month):
    return (person("ssi", month) > 0) | person("receives_ssi", month)


def va_eap_disability_without_ssi(person, year):
    return (
        person("is_disabled", year)
        | (person("social_security_disability", year) > 0)
        | person("is_fully_disabled_service_connected_veteran", year)
    )


def va_eap_disability_test(person, month):
    # Manual B.6.c: "A disabled individual is a person who is receiving
    # Social Security disability, Railroad Retirement disability,
    # Supplemental Security Income as disabled, 100% Veterans
    # Administration disability benefits, or who has been certified as
    # permanently and totally disabled for Medicaid purposes."
    year = month.this_year
    ssi_disabled = va_eap_ssi(person, month) & person("is_ssi_disabled", year)
    return va_eap_disability_without_ssi(person, year) | ssi_disabled
