from policyengine_us.model_api import *


class va_eap_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Disabled under Virginia EAP"
    documentation = "Person with a disability, a Social Security disability benefit, SSI received on the basis of disability, or a 100% service-connected Veterans Administration disability. Railroad Retirement disability and Medicaid certification of permanent and total disability are covered only through is_disabled."
    reference = (
        # PDF pages 14-15, 31, 52
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=14",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section10/",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        return va_eap_disability_test(
            person, period, va_eap_ssi(person, period, FUEL_MONTH)
        )


# Use the opening month of each application window (Manual pages 14-15).
FUEL_MONTH = 10
COOLING_MONTH = 6


def va_eap_ssi(person, period, month):
    application_month = period.first_month.offset(month - 1, "month")
    return (person("ssi", application_month) > 0) | person(
        "receives_ssi", application_month
    )


def va_eap_disability_test(person, period, receives_ssi):
    # Manual B.6.c: "A disabled individual is a person who is receiving
    # Social Security disability, Railroad Retirement disability,
    # Supplemental Security Income as disabled, 100% Veterans
    # Administration disability benefits, or who has been certified as
    # permanently and totally disabled for Medicaid purposes."
    social_security_disability = person("social_security_disability", period) > 0
    ssi_disabled = receives_ssi & person("is_ssi_disabled", period)
    full_va_disability = person("is_fully_disabled_service_connected_veteran", period)
    return (
        person("is_disabled", period)
        | social_security_disability
        | ssi_disabled
        | full_va_disability
    )
