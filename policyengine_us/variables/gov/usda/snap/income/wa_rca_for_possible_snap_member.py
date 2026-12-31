from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def left_out_students(person, year, parameters):
    """Students whom SNAP leaves out in every month of the year.

    Another home's entry stores false for a month that this home left blank,
    and SNAP then counts the student. That home keeps its average.
    """
    months = year.get_subperiods(MONTH)
    left_out = [_left_out_in_month(person, month, parameters) for month in months]
    return np.all(left_out, axis=0)


def _left_out_in_month(person, period, parameters):
    """Students whom SNAP leaves out, without asking a rule that reads pay.

    is_snap_ineligible_student can read pay through the parents' exception,
    and SNAP's pay reads this answer. So take an entry, or a home without a
    child under 12, where that exception can't apply.
    """
    if has_input_for_period(person.simulation, "is_snap_ineligible_student", period):
        return person("is_snap_ineligible_student", period)
    limit = parameters(period).gov.usda.snap.student.child_age_limit.single_parent
    child = person("age_in_month", period) < limit
    return (
        person("is_snap_higher_ed_student", period.this_year)
        & ~person("meets_snap_non_parent_student_exception", period)
        & ~person.spm_unit.any(child)
    )


class wa_rca_for_possible_snap_member(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Washington Refugee Cash Assistance that can reach a SNAP member"
    defined_for = StateCode.WA
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.10#c_2_i",
        "https://www.law.cornell.edu/cfr/text/7/273.11#d_1",
        "https://www.law.cornell.edu/cfr/text/7/273.1#b_2",
    )
    documentation = (
        "This amount is zero if every recipient is a student whom SNAP leaves "
        "out all year, while wa_rca_countable_for_snap determines how much SNAP "
        "counts."
    )

    def formula(spm_unit, period, parameters):
        grant = spm_unit("wa_rca", period)
        if not np.any(grant > 0):
            return grant
        person = spm_unit.members
        recipient = person("wa_rca_recipient", period)
        left_out = left_out_students(person, period.this_year, parameters)
        reaches_snap = spm_unit.any(recipient & ~left_out)
        return where(reaches_snap, grant, 0)
