from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    certifiable_child,
    has_unknown_parent,
    lives_with_another_adult,
    parent_or_stepparent,
)
from policyengine_us.variables.gov.states.tx.tanf.income.unearned.tx_tanf_applied_income import (
    income_before_needs,
    remaining_income,
)
from policyengine_us.variables.gov.states.tx.tanf.income.unearned.tx_tanf_gross_child_support import (
    collects_for_others,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class tx_tanf_has_unsettled_income(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas TANF income depends on a fact that the entries leave open"
    definition_period = MONTH
    documentation = (
        "The home has an adult who may be a child's parent or another relative, or a "
        "second family, or a person outside the certified group, such as a child on "
        "SSI, who may or may not be the child of a parent disqualified by immigration "
        "status. Parent ids settle this. Or child support is entered on an adult who "
        "may have a child on SSI. Support entered on each child settles that. The rules "
        "give these homes different grants. Until then, everyone's income counts with "
        "the ordinary deductions, income at the recognizable needs amount fails where "
        "the chart doesn't apply, and the grant keeps its cents. This is false if the "
        "open relation makes no difference."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        needs = parameters(period).gov.states.tx.tanf.needs_standard
        parent = person("tx_tanf_immigration_disqualified_parent", period)
        non_parent = person("tx_tanf_immigration_disqualified_non_parent", period)
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        child = person("tx_tanf_age_eligible_child", period)

        # Income up to one person's needs counts for nothing if the adult is a parent,
        # and none counts if the adult is another relative.
        income = income_before_needs(person, period, parameters)
        own_needs = needs.budgetary_needs.caretaker_without_second_parent.calc(1)
        open_adult = (
            ~eligible_status & ~child & ~parent & ~non_parent & (income > own_needs)
        )
        # The certified group takes in every other adult who files a return.
        open_filer = (
            person("tx_tanf_eligible_parent", period)
            & ~parent_or_stepparent(person, period)
            & lives_with_another_adult(person, period)
        )

        # A disqualified parent's income with and without the needs of a person who may
        # be the parent's child. Above the limit, there is no grant either way. The
        # chart from October 2026 rounds a quarter of the budgetary needs.
        without, with_open = remaining_income(person, period, parameters)
        lowest = spm_unit.sum(parent * with_open)
        limit = np.ceil(
            spm_unit("tx_tanf_budgetary_needs", period) * needs.recognizable_needs.rate
        )
        open_needs = (spm_unit.sum(parent * without) > lowest) & (lowest <= limit)

        # A-1326.2: support is the income of the children it is for, and arrears are the
        # caretaker's own. A child on SSI may be the adult's if an id is missing.
        year = period.this_year
        group_child = certifiable_child(person, period)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        child_on_ssi = group_child & on_ssi
        may_be_for_child_on_ssi = (
            linked_child_count(person, year, child_on_ssi) > 0
        ) | person.spm_unit.any(child_on_ssi & has_unknown_parent(person, period))
        open_support = (
            (person("child_support_received", year) > 0)
            & collects_for_others(person, period)
            & may_be_for_child_on_ssi
            # Support that a person on SSI collects for a child on SSI never counts.
            & (~on_ssi | person.spm_unit.any(group_child & ~on_ssi))
        )

        return spm_unit.any(group_child) & (
            spm_unit.any(open_adult | open_filer | open_support) | open_needs
        )
