from policyengine_us.model_api import *


class va_eap_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Disabled under Virginia EAP"
    documentation = "Person with a disability, a Social Security disability benefit, SSI received on the basis of disability, or a 100% service-connected Veterans Administration disability. Railroad Retirement disability and Medicaid certification of permanent and total disability are covered only through is_disabled. SSI counts if received in October and November before the benefit year, when Virginia takes fuel assistance applications, so enter ssi or receives_ssi for those months. Enter them for everyone in the simulation, because people without an entry then read as zero. SSI in October of the benefit year stands in if that fall has no entries, or if October and November differ, because no entry gives the month of application."
    reference = (
        # PDF pages 14-15, 31, 52, 56
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=14",
        # Fuel assistance for federal fiscal year 2026: applications from
        # October 14 to November 14, 2025.
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=4",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section10/",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.dss.eap
        elderly = person("age", period) >= p.age.elderly
        this_fall, last_fall = va_eap_fuel_months(person.simulation, period, parameters)
        disabled = va_eap_disability_test(person, period, this_fall)
        if not last_fall:
            return disabled

        def members(disabled):
            return person.spm_unit.sum(elderly | disabled)

        # Manual D.9: "No change to increase or decrease the maximum benefit
        # of an approved case will be made", so the month of application
        # decides, and no entry gives it. Keep the stand-in unless October
        # and November both rule it out. Then take the nearer month.
        october, november = [
            va_eap_disability_test(person, period, month) for month in last_fall
        ]
        october_fewer = members(october) <= members(november)
        fewer = where(october_fewer, october, november)
        more = where(october_fewer, november, october)
        disabled = where(members(disabled) < members(fewer), fewer, disabled)
        return where(members(disabled) > members(more), more, disabled)


# Manual chapter A.9 (PDF pages 14-15): fuel assistance applications run from
# "the second Tuesday in October until the second Friday in November" and
# cooling assistance applications "from June 15 through August 15".
FUEL_MONTHS = (10, 11)
COOLING_MONTHS = (6, 7, 8)


def va_eap_fuel_months(simulation, period, parameters):
    """October of the benefit year, and the months of application if known.

    The benefit year is the federal fiscal year, so households apply in the
    fall before it.
    """
    last_fall = [period.last_year.first_month.offset(m - 1) for m in FUEL_MONTHS]
    this_fall = period.first_month.offset(FUEL_MONTHS[0] - 1)

    def entered(month):
        return any(
            has_input_for_period(simulation, name, month)
            for name in ("ssi", "receives_ssi")
        )

    if any(entered(month) for month in last_fall):
        return this_fall, last_fall

    # Core never carries an entry back, so what was entered only for the
    # benefit year reads as zero last fall. SSI that is calculated in both
    # years is known last fall if that year has an age and each entry below
    # that the benefit year has.
    p = parameters(period).gov.ssa.ssi
    names = [
        "is_blind",
        "meets_ssi_disability_criteria",
        "is_ssi_disabled",
        "is_full_time_student",
        "immigration_status",
        "takes_up_ssi_if_eligible",
        "ssi_countable_resources",
        *p.eligibility.resources.countable,
        *p.income.sources.earned,
        *p.income.sources.unearned,
    ]

    def known(name, year):
        return has_input_or_carry_over(simulation, name, year)

    calculated = known("age", period.last_year) and all(
        known(name, period.last_year) for name in names if known(name, period)
    )
    if calculated and not entered(this_fall):
        return this_fall, last_fall
    # Otherwise October of the benefit year stands in.
    return this_fall, []


def va_eap_cooling_months(period):
    return [period.first_month.offset(m - 1) for m in COOLING_MONTHS]


def va_eap_ssi(person, month):
    return (person("ssi", month) > 0) | person("receives_ssi", month)


def va_eap_disability_test(person, period, month):
    # Manual B.6.c: "A disabled individual is a person who is receiving
    # Social Security disability, Railroad Retirement disability,
    # Supplemental Security Income as disabled, 100% Veterans
    # Administration disability benefits, or who has been certified as
    # permanently and totally disabled for Medicaid purposes."
    social_security_disability = person("social_security_disability", period) > 0
    # Someone who got SSI as disabled last fall stays disabled for that
    # application if work ends the SSI disability in the benefit year.
    ssi_disabled = va_eap_ssi(person, month) & (
        person("is_ssi_disabled", period) | person("is_ssi_disabled", month.this_year)
    )
    full_va_disability = person("is_fully_disabled_service_connected_veteran", period)
    return (
        person("is_disabled", period)
        | social_security_disability
        | ssi_disabled
        | full_va_disability
    )
