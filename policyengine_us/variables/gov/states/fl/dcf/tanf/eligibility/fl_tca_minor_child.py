from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    with_linked_families,
    young_family_is_split,
)


class fl_tca_minor_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Florida TCA age limits for a minor child"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.0252.html",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=49",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-207",
    )
    documentation = """
    Under 18, or under 19 and a full-time student in secondary school or its
    equivalent, through the month of that birthday. A child born on the first
    of the month ages out in the birthday month itself. Enter monthly_age to
    show the birthday month and social_security_birth_day for a birthday on
    the first. A full-time student who shares a two-person marital unit is
    married and so isn't a minor child. Nobody else who shares one gets the
    month of the birthday. A married person under 18 who isn't a full-time student
    still meets the age limits here, but fl_tca_eligible doesn't take one for the
    family's minor child. The model doesn't check divorce or emancipation. If a child
    and a parent can have different SPM units and a parent is under 19 (see
    fl_tca_is_in_filing_unit), only the age limits count.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        full_time = person("fl_tca_is_full_time_high_school_student", period)
        age_limit = where(full_time, p.student, p.non_student)
        under_limit = person("age_in_month", period) < age_limit
        # Rule 65A-4.207(2): eligible "through the month of" the birthday
        # "unless born on the first day of the month". A yearly age changes
        # every January, so only an entered monthly age shows a January
        # birthday.
        was_under_limit = person("age_in_month", period.last_month) < age_limit
        entered = person("medicaid_ltss_monthly_age_explicit_marker", period)
        born_on_first = person("social_security_birth_day", period.this_year) == 1
        # Section 414.0252(8): a minor child isn't married. Without marital
        # units, the model can pair a grown child with the tax unit head as a
        # couple, but not one who is a full-time student. Nobody in a couple gets
        # the extra month.
        couple = person.marital_unit.nb_persons() == 2
        birthday_month = (
            was_under_limit
            & (entered | (period.start.month > 1))
            & ~born_on_first
            & ~couple
        )
        married = couple & person("is_full_time_student", period.this_year)
        # Without parent ids, the model can't put a young family together that may be
        # split between two SPM units.
        families = with_linked_families(
            person.spm_unit.reference_entity, period, parameters
        )
        split = young_family_is_split(families.members, period, parameters)
        return where(split, under_limit, (under_limit | birthday_month) & ~married)
