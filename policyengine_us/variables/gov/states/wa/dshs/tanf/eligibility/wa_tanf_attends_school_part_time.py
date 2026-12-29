from policyengine_us.model_api import *


class wa_tanf_attends_school_part_time(Variable):
    value_type = bool
    entity = Person
    label = "Attends secondary school less than full time for Washington TANF and SFA"
    documentation = (
        "Enter true for a student of 18 to 20 in secondary school, or in training at "
        "the same level, whom the school doesn't count as a full-time student. "
        "Without this entry, an 18-year-old in secondary school counts as a child. "
        "With it, the student and the student's income no longer count next to a "
        "younger child. "
        "A false is_full_time_student doesn't change that: once it is entered for "
        "one person in a run, everybody without an entry reads false."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005"
