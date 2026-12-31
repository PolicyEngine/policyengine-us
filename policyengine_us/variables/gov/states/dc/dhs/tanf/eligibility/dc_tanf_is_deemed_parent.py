from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    possible_parent,
)


def with_spouse(person, period, parent):
    """The parents, and their spouses on the same return or in the same marriage."""
    filer = person("is_tax_unit_head_or_spouse", period.this_year)
    couple = parent & filer
    married = (person.marital_unit.nb_persons() == 2) & person.marital_unit.any(couple)
    return parent | (filer & (person.tax_unit.any(couple) | married))


def parent_of_paid_child(person, period, excluded=None):
    year = period.this_year
    member = person("dc_tanf_is_assistance_unit_member", period)
    child = person("dc_pap_eligible_child", period)
    paid = child & member & ~dc_tanf_receives_ssi(person, period)
    if excluded is not None:
        paid &= ~excluded
    old_enough, parent, _, _ = dc_tanf_parent_entries(person, period, paid)
    # A tax claim alone cannot distinguish a parent from a grandparent.
    # Use reported parenthood for unlinked children only in the same
    # return, without another generation of adults in the home.
    filer = person("is_tax_unit_head_or_spouse", year)
    unlinked = paid & ~has_parent_ids(person, year)
    other_adult = ~child & ~filer
    single_return = person.spm_unit.sum(person("is_tax_unit_head", year)) == 1
    reported = (
        filer
        & possible_parent(person, year)
        & person.tax_unit.any(unlinked)
        & single_return
        & ~person.spm_unit.any(other_adult)
    )
    parent = person.spm_unit.any(paid) & (parent | reported)
    if excluded is None:
        return parent
    # For POWER, if a child names no parents, any adult who is old enough counts as
    # one. Otherwise the pay of a parent without entries would count nowhere. A count
    # of own children on somebody else only shows that an adult is no parent, unless
    # the two are married.
    counted = person("own_children_in_household", year) > 0
    known = with_spouse(person, period, parent | counted)
    may_be_parent = filer & old_enough & (known | ~person.spm_unit.any(counted))
    return parent | (person.spm_unit.any(unlinked) & may_be_parent)


class dc_tanf_is_deemed_parent(Variable):
    value_type = bool
    entity = Person
    label = "Excluded SSI parent of a paid DC TANF child"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(d)(1)",
    )

    # The model's payment schedule begins in October 2016.
    def formula_2016_10_01(person, period, parameters):
        member = person("dc_tanf_is_assistance_unit_member", period)
        return (
            ~member
            & dc_tanf_receives_ssi(person, period)
            & parent_of_paid_child(person, period)
        )
