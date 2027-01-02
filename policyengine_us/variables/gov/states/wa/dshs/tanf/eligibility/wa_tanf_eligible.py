from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_left_out_for_school,
    get_wa_pregnancy_partner,
    get_wa_ssi_applies,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_demographic_eligible import (
    get_wa_too_old_for_part_time_school,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


class wa_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington TANF eligible"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("wa_tanf_demographic_eligible", period)
        # Somebody on SSI isn't in the unit (WAC 388-408-0020(1)(d)), so that
        # person's status doesn't make the others eligible.
        person = spm_unit.members
        tanf = person("wa_tanf_immigration_status_eligible", period)
        has_tanf_eligible_immigrant = spm_unit.any(
            tanf
            & ~get_wa_ssi_applies(person, period, parameters)
            & ~get_wa_left_out_for_school(person, period, parameters)
            & ~get_wa_pregnancy_partner(person, period, parameters)
        )
        if period.start >= instant("2015-01-01"):
            # WAC 388-400-0005(3). As in SFA, a child on SSI can qualify
            # the caretaker even though the child receives no grant.
            year = period.this_year
            p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
            student = person("is_in_secondary_school", year)
            age = person("age", year)
            # Aid lasts through the month of the 18th birthday.
            # Monthly ages or the birth month show it.
            turns_18 = (age == p.non_student) & (
                (person("age_in_month", period) < p.non_student)
                | (person("age_in_month", period.last_month) < p.non_student)
                | (person("social_security_birth_month", year) >= period.start.month)
            )
            child = (turns_18 | (age < where(student, p.student, p.non_student))) & ~(
                get_wa_too_old_for_part_time_school(person, period, parameters)
            )
            # WAC 388-424-0015(1)(b) gives SFA to residents with any lawful status.
            sfa = person("wa_sfa_immigration_status_eligible", period)
            status = person("immigration_status", year)
            documented = status != status.possible_values.UNDOCUMENTED
            # An entry for somebody else stores false for this student.
            not_entered = has_input_for_period(
                person.simulation, "is_full_time_student", year
            ) and ~entered_by_person(person, "is_full_time_student", year)
            pathway = parameters(period).gov.states.wa.dshs.sfa.student_pathway
            older_student = person("wa_sfa_student_pathway_eligible", period) | (
                student
                & not_entered
                & pathway.age_eligible.calc(age)
                & ~person("wa_tanf_attends_school_part_time", year)
            )
            has_tanf_eligible_immigrant = has_tanf_eligible_immigrant & (
                spm_unit.any(child & (sfa | tanf | documented))
                | spm_unit.any(person("is_pregnant", period))
                | (spm_unit.nb_persons() == 1)
                | spm_unit.any(older_student)
            )
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        income_eligible = spm_unit("wa_tanf_income_eligible", period)
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & (has_tanf_eligible_immigrant | show_all)
            & income_eligible
            & resources_eligible
        )
