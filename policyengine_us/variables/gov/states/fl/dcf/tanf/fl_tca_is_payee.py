from policyengine_us.model_api import *


class fl_tca_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the Florida TCA parent or relative payee"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=30"
    documentation = """
    By default, a parent who lives with their own child is the payee, unless
    the parent meets the age limits for a minor child and lives with somebody
    who doesn't, because that person is then paid for them. A parent is found by
    a child count, a parent ID, is_mother or is_father. Without those, the payee
    is the oldest in a family where everybody meets those age limits, or a tax
    unit head aged 18 or older with a minor child in the tax unit. Set this input for a
    relative payee, or when a parent's role is different.
    An entry for one person sets everybody without an entry to false, so enter
    it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        year = period.this_year
        parent = (
            person("is_parent", year)
            | person("is_mother", year)
            | person("is_father", year)
        )
        age = person("age", year)
        size = person.spm_unit("spm_unit_size", year)
        minor_child = person("fl_tca_minor_child", period)
        other_payee = person.spm_unit.any(~minor_child)
        oldest = person.get_rank(person.spm_unit, -age) == 0
        heads_minors = oldest & ~other_payee & (size > 1)
        other_minor_children = person.tax_unit.sum(minor_child) - minor_child
        heads_family = (
            person("is_tax_unit_head", year) & (age >= 18) & (other_minor_children > 0)
        )
        return (parent | heads_minors | heads_family) & ~(minor_child & other_payee)
