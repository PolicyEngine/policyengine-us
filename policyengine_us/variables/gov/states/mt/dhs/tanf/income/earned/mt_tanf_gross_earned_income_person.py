from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.income.earned.mt_tanf_school_attendance import (
    MTTANFSchoolAttendance,
)


class mt_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Montana Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.415",
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        return add(person, period, sources.earned)

    # January 1999 is the first full month under the December 1998 minor-child definition.
    def formula_1999_01_01(person, period, parameters):
        earnings = mt_tanf_gross_earned_income_person.formula(
            person, period, parameters
        )
        p = parameters(period).gov.states.mt.dhs.tanf.age_threshold
        age = person("monthly_age", period)
        attendance = person("mt_tanf_school_attendance", period)
        use_annual = attendance == MTTANFSchoolAttendance.USE_ANNUAL
        year = period.this_year
        attending = where(
            use_annual,
            person("is_in_k12_school", year),
            attendance != MTTANFSchoolAttendance.NONE,
        )
        full_time_high_school = where(
            use_annual,
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year),
            attendance == MTTANFSchoolAttendance.FULL_TIME_HIGH_SCHOOL,
        )
        # The SPM unit supplies the filing-unit members for the income calculation.
        excluded = attending & (
            (age < p.minor_child)
            | ((age < p.student_dependent) & full_time_high_school)
        )
        return where(excluded, 0, earnings)
