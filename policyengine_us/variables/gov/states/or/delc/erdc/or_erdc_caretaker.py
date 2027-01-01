from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class or_erdc_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC filing group caretaker"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        member = person("or_erdc_filing_group_member", period)
        child = person("or_erdc_filing_group_child", period)
        filer = person("is_tax_unit_head_or_spouse", year)
        is_parent = person("is_parent", year)
        numbered = person("or_erdc_filing_group_override", period) > 0
        # An adult dependent who is only expecting a child isn't a caretaker.
        # Where the entries can't tell whose child a count refers to, the tax
        # filers are the caretakers. That includes a student of 18 who files.
        unclear = unit("or_erdc_filing_group_unclear", period)
        adult = member & ~child
        shown = adult & (filer | numbered | (is_parent & ~unclear))
        adult = where(unit.any(shown), shown, adult)
        # OAR 414-175-0015(2)(e): a minor parent may apply as the caretaker of
        # her own child. An 18-year-old student is treated alike, since a
        # caretaker is whoever is responsible for the child, under OAR
        # 414-175-0002(9). When an adult applies for her too she is a child.
        # She still counts beside the other parent, when she files a return
        # and doesn't live with a parent of her own.
        parent = is_parent | (filer & person.tax_unit.any(child & ~filer))
        first, second = co_resident_parent_indices(person, year)
        beside_adult = parent & filer & (first < 0) & (second < 0)
        young = where(unit.any(adult), beside_adult, parent | filer)
        nothing_entered = ~unit("or_erdc_family_entered", period)
        return where(
            unclear & (unit.any(filer) | nothing_entered),
            member & (filer | (adult & numbered)),
            adult | (member & child & young),
        )
