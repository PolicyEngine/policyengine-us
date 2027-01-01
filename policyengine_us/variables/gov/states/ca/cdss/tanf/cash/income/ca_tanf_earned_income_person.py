from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def full_time_pupils(person, month, parameters):
    """Children under 19 entered as full-time pupils, and those who can be pupils.

    MPP 44-111.221 and .224 exempt a full-time pupil's earnings, for applicants
    too. A minor parent who counts as an adult in the unit isn't a child there, so
    leave out parents, their spouses and units without an adult. Without an entry
    about school, a person under 18 can be a pupil but isn't known to be one.
    """
    year = month.this_year
    k12 = person("is_in_k12_school", year)
    k12_entered = reported(person, "is_in_k12_school", year)
    school = person("is_in_secondary_school", year) | (k12 & k12_entered)
    enrolled = school | person("is_full_time_college_student", year)
    full_time = where(
        reported(person, "is_full_time_student", year),
        person("is_full_time_student", year),
        enrolled,
    )
    age = each_age_in_month(person, month)
    p = parameters(month).gov.hhs.tanf.cash.eligibility.age_limit
    child = age < where(school, p.student, p.non_student)
    parent = person("is_parent", year) | person("ca_tanf_parent_or_spouse", year)
    known = full_time & child & ~parent & person.spm_unit.any(~child)
    studies = enrolled | full_time
    possible = age < where(studies, p.student, p.non_student)
    return known, possible & (studies | ~k12_entered)


def earned_from_sources(person, period, parameters):
    p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
    # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is
    # excluded from the AU (MPP 82-832.1(d)), is not counted.
    is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
    exempt, _ = full_time_pupils(person, period, parameters)
    return add(person, period, p.earned) * (is_member & ~exempt)


def earned_in_month(person, month, parameters):
    """Each person's earnings in the month, entered or worked out.

    Once one person enters an amount for a month, Core stores zero for
    everybody without an entry, also in other homes. In the home with the entry
    that zero stays for a child who can be a pupil (MPP 44-111.221).
    """
    name = "ca_tanf_earned_income_person"
    earned = person(name, month)
    if not has_input_for_period(person.simulation, name, month):
        return earned
    worked_out = earned_from_sources(person, month, parameters)
    entered = reported(person, name, month)
    _, can_be_pupil = full_time_pupils(person, month, parameters)
    as_stored = entered | (can_be_pupil & person.spm_unit.any(entered))
    return where(as_stored, earned, worked_out)


class ca_tanf_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "California CalWORKs gross earned income per person"
    unit = USD
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html",
        # PDF pages 19-20, 48
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=19",
    )

    def formula(person, period, parameters):
        return earned_from_sources(person, period, parameters)
