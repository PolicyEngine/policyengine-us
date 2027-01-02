from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    reported_false,
)


class ak_atap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Alaska ATAP eligible"
    definition_period = MONTH
    documentation = (
        "Set is_full_time_student to false for an 18-year-old pupil who attends "
        "school part time. Without an entry for that pupil, full-time attendance "
        "is assumed."
    )
    reference = (
        "https://www.akleg.gov/basis/statutes.asp?media=print&secStart=47.27.900&secEnd=47.27.900",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470",
        "https://health.alaska.gov/en/services/alaska-temporary-assistance/",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        # Demographic: use federal TANF demographic eligibility
        demographic = spm_unit("is_demographic_tanf_eligible", period)
        # AS 47.27.900(9)(A)(ii): at 18 only a full-time pupil is a dependent child.
        # Core reads a blank is_full_time_student as false once somebody else has an
        # entry, so only the pupil's own answer counts. A chart can turn that answer
        # into true, so the value itself has to be false too.
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = each_age_in_month(person, period)
        student = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year)
        part_time_pupil = (
            (age >= p.non_student)
            & student
            & reported_false(person, "is_full_time_student", year)
            & ~full_time
            & ~person("is_pregnant", year)
        )
        qualifies = person("is_person_demographic_tanf_eligible", period)
        # Federal eligibility uses annual age. A sibling may still be
        # under the Alaska limit in the month being tested.
        age_limit = where(student, p.student, p.non_student)
        child_this_month = (age < age_limit) & ~part_time_pupil
        demographic = demographic | spm_unit.any(
            child_this_month & (person("age", year) >= age_limit)
        )
        nobody_else = ~spm_unit.any((qualifies & ~part_time_pupil) | child_this_month)
        demographic = demographic & ~(
            spm_unit.any(qualifies & part_time_pupil) & nobody_else
        )

        # Immigration: use federal (state follows federal qualified alien rules)
        immigration = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )

        # Resources eligibility
        resources_eligible = spm_unit("ak_atap_resources_eligible", period)

        # Gross income test (185% standard)
        gross_income_eligible = spm_unit("ak_atap_gross_income_eligible", period)

        # Net income test (need standard)
        net_income_eligible = spm_unit("ak_atap_net_income_eligible", period)

        return (
            demographic
            & immigration
            & resources_eligible
            & gross_income_eligible
            & net_income_eligible
        )
