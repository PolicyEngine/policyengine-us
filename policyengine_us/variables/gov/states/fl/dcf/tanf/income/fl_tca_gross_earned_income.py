from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_be_sibling_of_student_parent,
    gets_ssi,
    is_payee_by_mark_or_return,
    reached_age_limit,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class fl_tca_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Florida TCA gross earned income after the student exclusion"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=30",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=20",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Section 414.095(11)(b): earnings of a child aged 19 or younger who
        # attends high school full time don't count. A payee's earnings do. So do
        # those of a student past the age limit who qualifies because of her own
        # pregnancy: she isn't in the group as a minor child (DCF 2420.0363). The
        # earnings of a person outside the filing unit don't count. If a young family can
        # be split between two SPM units, only a payee's earnings do.
        # If nobody is left out because the entries fit two families, the earnings of
        # two kinds of students still don't count, as before: those on SSI, unless a
        # mark, the tax unit or age makes them the payee, and those under the age limit
        # beside an only adult who can be their brother or sister, unless a
        # child's ID identifies the student as a parent payee (rule 65A-4.209).
        # Parent ids can link a family between SPM units (see family_units).
        person = with_linked_families(
            person.spm_unit.reference_entity, period, parameters
        ).members
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        age = np.floor(person("age_in_month", period))
        own_grant = (
            person("fl_tca_pregnancy_eligible", period)
            & ~person("fl_tca_minor_child", period)
            & ~young_family_is_split(person, period, parameters)
        )
        in_unit = person("fl_tca_is_in_filing_unit", period)
        receives_ssi = gets_ssi(person, period)
        on_ssi = receives_ssi & ~is_payee_by_mark_or_return(person, period, parameters)
        named = (
            linked_child_count(person, period, person("fl_tca_minor_child", period)) > 0
        )
        beside_sibling = (
            ~reached_age_limit(person, period, parameters)
            & person.spm_unit.any(in_unit & receives_ssi)
            & (receives_ssi | ~named)
            & can_be_sibling_of_student_parent(person, period, parameters)
        )
        counts = person("fl_tca_is_payee", period) | own_grant
        excluded = (
            (age <= p.student_max_age)
            & person("fl_tca_is_full_time_high_school_student", period)
            & (~counts | on_ssi | beside_sibling)
        ) | ~in_unit
        earnings = person("fl_tca_monthly_earned_income", period)
        return where(excluded, 0, earnings)
