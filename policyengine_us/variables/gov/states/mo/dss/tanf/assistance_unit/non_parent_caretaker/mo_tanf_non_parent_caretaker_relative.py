from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class mo_tanf_non_parent_caretaker_relative(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF non-parent caretaker of a dependent child, payable or not"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-300",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-35/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # A caretaker is a tax-unit head or spouse, not claimed as a
        # dependent, whose tax unit has a dependent child; see
        # mo_tanf_is_assistance_unit_member.
        dependent_child = person("mo_tanf_dependent_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        status_eligible = person("mo_tanf_immigration_status_eligible", period)
        case_child = dependent_child & status_eligible
        # The relationship comes before the immigration test, which only
        # decides who gets paid. So a marked relative stays a caretaker when
        # they, or all of the children in their care, fail that test. The
        # children who pass it decide where there are any.
        has_case_child = person.tax_unit.any(case_child)
        child_in_care = dependent_child & (status_eligible | ~has_case_child)
        caretaker = head_or_spouse & ~is_dependent & person.tax_unit.any(child_in_care)
        non_parent = person("mo_tanf_is_non_parent_caretaker", period.this_year)
        # 13 CSR 40-2.300(5)(D) admits a needy non-parent caretaker relative
        # or guardian only "if there are no natural or adoptive parents in
        # the home", and DSS Manual 0210.005.10 excludes "A legal guardian
        # or NPCR if a biological or adoptive parent is in the home." Two
        # signals mark a parent in the home:
        # - a caretaker not marked as a non-parent, presumed to be a parent
        #   only for unknown child parent ids, or identified by the parent
        #   flag, including one who receives SSI (excluded from the unit,
        #   but still in the home);
        # - any other member of the tax unit marked as a parent of a
        #   dependent child, such as an adult daughter claimed as the
        #   grandparent's dependent. A parent who is a cash-eligible child
        #   is left out: DSS Manual 0210.005.05 makes the parent the
        #   caretaker payee "unless that parent is also a cash eligible
        #   child". A minor parent on SSI is not cash-eligible
        #   (0210.005.10), so she still counts.
        # The check covers the tax unit only, so a parent who files a
        # separate return is not seen.
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        # A child who fails the immigration rules is not cash-eligible either.
        cash_eligible_child = case_child & ~is_ssi_recipient
        parent = person("mo_tanf_is_parent_of_dependent_child", period.this_year)
        other_parent = parent & ~cash_eligible_child
        unknown_child = child_in_care & ~has_parent_ids(person, period.this_year)
        # A known child's ids override the presumed parenthood of an
        # unmarked head/spouse; retain the proxy only for unknown links.
        parent_caretaker = caretaker & (parent | person.tax_unit.any(unknown_child))
        parent_in_home = person.tax_unit.any(
            (parent_caretaker | other_parent) & ~non_parent
        )
        return caretaker & non_parent & ~parent_in_home
