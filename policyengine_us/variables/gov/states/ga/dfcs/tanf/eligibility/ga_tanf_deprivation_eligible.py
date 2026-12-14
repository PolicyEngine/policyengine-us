from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_any,
)


class ga_tanf_deprivation_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Georgia TANF deprivation requirement"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1318/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=27",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.deprivation
        p_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        person = spm_unit.members
        # Section 1315: deprivation is based on the parents of the dependent
        # children. A dependent child is a tax unit dependent under 18, or
        # under 19 and in secondary school. A child who receives SSI or
        # fails the citizenship requirement still counts.
        in_school = person("is_in_secondary_school", period.this_year)
        age_limit = where(in_school, p_age.student, p_age.non_student)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        dependent_child = is_dependent & (person("age", period.this_year) < age_limit)
        # A child with parent_1_id or parent_2_id belongs to the people in
        # the home those ids name. A child without ids belongs to a person
        # on the child's tax return who reports a child of their own. A
        # parent's spouse is not added, because a stepparent is not the
        # child's parent.
        named_parent = is_parent_of_any(person, period.this_year, dependent_child)
        # The tax unit head and spouse stand in for the parents only when
        # the household gives no parent information: no one in the SPM unit
        # reports a child of their own or is named by a parent id. They stand
        # in for a child without ids and for an unborn child (Chart 1315.1
        # bases deprivation on the mother's husband). A child whose ids name
        # people outside the home has no parent in the home.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        has_ids = has_parent_ids(person, period.this_year)
        is_pregnant = person("is_pregnant", period.this_year)
        needs_stand_in = (dependent_child & ~has_ids) | is_pregnant
        parent_reported = person.spm_unit.any(person("is_parent", period.this_year))
        stand_in = (
            head_or_spouse & person.tax_unit.any(needs_stand_in) & ~parent_reported
        )
        parent = named_parent | stand_in
        # With one parent in the home, the child is deprived by the death or
        # absence of the other. Parents are counted for the whole SPM unit,
        # not for each child, so a family where only some children have both
        # parents in the home is tested as a two-parent family. Without
        # parent ids or a reported child, the model cannot tell a parent from
        # another adult the default roles pair with the head.
        two_parents = spm_unit.sum(parent) > 1
        # Section 1318: disability benefits are prima facie evidence of
        # incapacity; a reported disability stands in for the worker's
        # observation and the medical evidence.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        incapacitated = (
            person("is_disabled", period.this_year)
            | receives_ssi
            | (add(person, period, p.incapacity.benefits) > 0)
        )
        # Section 1319: recent connection to the work force. The look-backs
        # of 4 weeks, 6 months and 12 months are read from the current
        # period.
        works_enough = (
            person("weekly_hours_worked", period.this_year)
            >= p.recent_connection.weekly_hours
        )
        monthly_earnings = person("ga_tanf_gross_earned_income", period)
        earned_enough = (
            monthly_earnings * p.recent_connection.earnings.months
            >= p.recent_connection.earnings.amount
        )
        receives_benefits = add(person, period, p.recent_connection.benefits) > 0
        # Chart 1319.1: an undocumented parent cannot supply the recent
        # connection.
        immigration_status = person("immigration_status", period.this_year)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        connected = (works_enough | earned_enough | receives_benefits) & ~undocumented
        # Section 1319 measures recent connection at application, so a
        # family already enrolled has established it.
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return (
            ~two_parents
            | spm_unit.any(parent & (incapacitated | connected))
            | is_enrolled
        )
