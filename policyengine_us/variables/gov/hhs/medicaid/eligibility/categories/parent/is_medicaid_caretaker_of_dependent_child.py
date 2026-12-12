from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dch.medicaid._caretakers import (
    ga_medicaid_caretakers_of,
)


class is_medicaid_caretaker_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent or caretaker relative of a dependent child"
    documentation = (
        "Whether the person is a parent or other caretaker relative living "
        "with a child under the dependent child age limit, before any test "
        "of whether the child is deprived of parental support. The parent "
        "and caretaker relative group (42 CFR 435.110) and the medically "
        "needy parent group (42 CFR 435.310) each apply their own "
        "deprivation rule to this relationship."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-20/1810-020-20-10/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1805-000-00/1805-030-00/1805-030-10/1805-030-10-25/",
    )

    def formula(person, period, parameters):
        # 42 CFR 435.110 covers parents and other caretaker relatives who
        # live with a dependent child and assume primary responsibility for
        # the child's care. Tax-unit filer roles proxy that relationship:
        # 42 CFR 435.4 names claiming the child as a tax dependent as an
        # indicator of primary responsibility, though the caretaker "is not
        # required to" claim the child (also Missouri DSS § 1805.030.10.25).
        # The model assigns tax-unit dependency from living arrangements
        # rather than actual filing, so non-filer caretakers are captured;
        # kinship itself is not encoded, so an unrelated filer who claims a
        # child is indistinguishable from a caretaker relative. That matches
        # the definition in states electing the 42 CFR 435.4 paragraph (3)
        # option to include any adult who lives with the child and assumes
        # primary responsibility for the child's care.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_dependent = person("is_tax_unit_dependent", period)
        is_dependent_child = person("is_medicaid_dependent_child", period)
        has_dependent_child_in_tax_unit = person.tax_unit.sum(is_dependent_child) > 0
        # A person claimed as a tax dependent is not the caretaker filer,
        # even if the spouse-inference formula ranks an adult dependent as
        # the tax-unit spouse.
        tax_unit_caretaker = (
            is_head_or_spouse & ~is_dependent & has_dependent_child_in_tax_unit
        )
        ga = person.household("state_code", period) == StateCode.GA
        if not ga.any():
            return tax_unit_caretaker
        return where(
            ga,
            ga_medicaid_caretakers_of(person, period, is_dependent_child),
            tax_unit_caretaker,
        )
