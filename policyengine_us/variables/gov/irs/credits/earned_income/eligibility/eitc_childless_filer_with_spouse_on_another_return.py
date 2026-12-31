from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import has_eitc_qualifying_child
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    shares_marital_unit_with_spouse,
)


class eitc_childless_filer_with_spouse_on_another_return(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Filer without a qualifying child whose spouse files another return"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/32",
        "https://www.law.cornell.edu/uscode/text/26/7703",
    )
    documentation = """
    Under IRC 32(d), this applies when two spouses share a marital unit of
    two and each heads a different tax unit. It is false for a joint return,
    a filer with a qualifying child, or people in separate marital units.
    Under IRC 7703(a)(2), is_separated_under_decree on either spouse makes
    it false for both. Before 2021, IRC 32(d) followed all of IRC 7703, so
    a head of household who lived apart from the spouse for the last six
    months counted as unmarried under 7703(b).
    """

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        own_row = np.arange(person.count)
        tax_units = person.tax_unit.reference_entity.members_entity_id
        head = person("is_tax_unit_head", period)
        decree = person("is_separated_under_decree", period)
        # False for a parent whom the other person's parent id names.
        can_be_spouse = shares_marital_unit_with_spouse(person, period)
        spouse_files_apart = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.marital_unit):
            spouse_files_apart |= (
                (other >= 0)
                & (other != own_row)
                & (tax_units[other] != tax_units)
                & head[other]
                & can_be_spouse[other]
                & ~decree[other]
            )
        married = tax_unit.any(head & can_be_spouse & ~decree & spouse_files_apart)
        # ARPA section 9623 took "within the meaning of section 7703" out of
        # 32(d) in the same year that it added the separated-spouse exception.
        if not parameters(period).gov.irs.credits.eitc.eligibility.separate_filer:
            status = tax_unit("filing_status", period)
            head_of_household = status == status.possible_values.HEAD_OF_HOUSEHOLD
            lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
            married = married & ~(head_of_household & lived_apart)
        return (
            married
            & ~tax_unit("tax_unit_is_joint", period)
            & ~has_eitc_qualifying_child(tax_unit, period)
        )
