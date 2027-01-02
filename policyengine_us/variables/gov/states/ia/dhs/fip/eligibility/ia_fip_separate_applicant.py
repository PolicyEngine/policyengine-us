from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    is_or_is_married_to,
    lives_with_another,
    names_parent,
    of_child_age,
    sum_of_own_children,
)
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import monthly_amount
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
)


class ia_fip_separate_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.IA
    label = "Iowa FIP applicant with a qualifying separate application"
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        # PDF pages 47, 58-61
        "https://hhs.iowa.gov/media/3968/download#page=47",
        # Manual 4-E pp. 90-96, income of self-supporting parents.
        "https://hhs.iowa.gov/media/3970/download#page=95",
    )

    def formula_2010_07_01(person, period, parameters):
        year = period.this_year
        choice = person("ia_fip_separate_application", year)
        c = choice.possible_values
        reported = choice != c.NOT_REPORTED
        if not np.any(reported):
            return reported

        role = person("ia_fip_reported_caretaker_role", period)
        r = role.possible_values
        unspecified = role == r.NOT_REPORTED
        parent = unspecified | (role == r.PARENT)
        child = of_child_age(person, period, parameters)
        eligible = person("ia_fip_immigration_status_eligible_person", period)
        ssi = person("ia_fip_excluded_for_ssi", period)
        linked = has_parent_ids(person, year)
        home = person.spm_unit

        def has(children):
            return sum_of_own_children(person, period, children) > 0

        # Manual 4-C p. 42. The SSI child can qualify the applying parent.
        through_ssi = (choice == c.SSI_CHILD) & has(child & eligible & ssi)
        # Pages 53-55. The minor's parent must live here and be off FIP.
        recipient = person("ia_fip_is_recipient", period)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        minor = (
            (choice == c.MINOR_PARENT)
            & child
            & (person("ia_fip_age_at_month_start", period) < age_limit.non_student)
            & names_parent(person, period, parent & ~recipient)
            & ~names_parent(person, period, recipient)
            & has(child & eligible)
        )
        if np.any(minor):
            # Until we can budget self-supporting parents under 41.27(8)"c",
            # keep the ordinary group if either adult has income. Read each
            # source directly because support allocation uses this election.
            income = person("ia_fip_nonexempt_earned_income_person", period) > 0
            for source in parameters(period).gov.states.ia.dhs.fip.income.unearned:
                income |= monthly_amount(person, source, period) > 0
            parent_income = is_or_is_married_to(person, income & ~ssi)
            minor = minor & ~names_parent(person, period, parent_income)
        # Only natural or adoptive parents can apply as spouses here.
        applying = (choice == c.SPOUSE) & parent
        spouse = lives_with_another(person, applying, person.marital_unit) & (
            parent | (role == r.STEPPARENT)
        )
        dependent = child & ~ssi
        shared = names_parent(person, period, applying) & names_parent(
            person, period, spouse
        )
        # A second resident parent of an applying child cannot be dropped
        # just because someone marked a separate application.
        own = dependent & names_parent(person, period, minor | applying)
        other_parent = parent & ~reported & has(own & eligible)
        married = (
            applying
            & has(dependent & eligible)
            & home.any(spouse & has(dependent))
            & ~home.any(dependent & shared)
        )
        # Do not infer whose children to omit or resolve competing elections.
        valid_parent = (
            (through_ssi | minor | married)
            & parent
            & eligible
            & ~ssi
            & (home.sum(reported) == 1)
            & ~home.any(child & ~linked)
            & ~home.any(other_parent)
        )

        # Page 56. The child names absent parents and reports the relative
        # application. An unmarked child with no links is never assigned to it.
        relative = ~child & (
            (unspecified | (role == r.PARENT))
            & person("is_tax_unit_head_or_spouse", year)
            & person("is_related_to_head_or_spouse", year)
        )
        kin = (
            (choice == c.CHILD_ONLY)
            & child
            & linked
            & ~names_parent(person, period, np.ones(person.count, dtype=bool))
            & (
                home.any(role == r.EXCLUDED_RELATIVE)
                | (
                    person("is_related_to_head_or_spouse", year)
                    & lives_with_another(person, relative)
                )
            )
        )
        # A shared absent parent also ties siblings together. Reject a
        # partial application instead of adding anyone by presumption.
        selected = kin | names_parent(person, period, valid_parent & ~through_ssi)
        incomplete = np.zeros(person.count, dtype=bool)
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        for other in group_member_indices(home):
            sibling = (
                (first != 0) & ((first == first[other]) | (first == second[other]))
            ) | ((second != 0) & ((second == first[other]) | (second == second[other])))
            omitted = (other >= 0) & dependent[other] & ~selected[other]
            incomplete |= selected & dependent & sibling & omitted
        valid_kin = kin & ~home.any(reported & ~kin)
        return (valid_parent | valid_kin) & ~home.any(incomplete)
