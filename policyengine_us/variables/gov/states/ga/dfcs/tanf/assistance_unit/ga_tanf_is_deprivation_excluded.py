from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    child_parents,
    is_parent_of,
    is_second_parent_of,
)


class ga_tanf_is_deprivation_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Left out of the Georgia TANF unit because a child is not deprived"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1622/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1624/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        year = period.this_year
        child = person("ga_tanf_is_child", period)
        dependent_child = child & person("ga_tanf_child_age_eligible", period)
        deprived = person("ga_tanf_is_deprived_child", period)
        # Section 1205 leaves out "a child who is not deprived". When no
        # child is deprived, ga_tanf_deprivation_eligible denies the family
        # and nobody is singled out.
        not_deprived = dependent_child & ~deprived & person.spm_unit.any(deprived)
        # Chart 1205.1 includes both parents "if the mutual child is
        # deprived". Otherwise the other parent is a stepparent or an
        # unmarried partner. A minor parent stays in with her own child.
        # A second parent no entry names stays in with a deprived child on
        # their own return for whom no parent is known.
        parent_known = np.logical_or.reduce(
            [is_parent for _, is_parent in child_parents(person, year)]
        )
        own_child = person("is_tax_unit_head", year) & person.tax_unit.any(
            deprived & ~parent_known
        )
        left_out = not_deprived | (
            ~child
            & (
                is_parent_of(person, year, not_deprived)
                | (
                    is_second_parent_of(
                        person, year, not_deprived, include_blocked=True
                    )
                    & ~own_child
                )
            )
        )
        return (
            left_out
            & ~is_parent_of(person, year, deprived)
            & ~is_second_parent_of(person, year, deprived)
        )
