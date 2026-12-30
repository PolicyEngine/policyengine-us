from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    outside_family,
    parent_roles,
)


def receives_ssi_or_ssp(person, period):
    """Whether SSI or its state supplement keeps the person out of the unit."""
    # Per MPP 82-832.1(d), a person who receives SSI/SSP is excluded from
    # the assistance unit by law, and per MPP 44-133.21 their aid payment
    # and income are left out of the AU's income and grant computation.
    # Reported receipt (receives_ssi) also excludes, covering people the
    # model computes as $0. The California state supplement covers
    # people paid SSP without a federal SSI payment.
    # NOTE: CalWORKs is computed annually, so an ssi or state supplement
    # amount in any month excludes the person for the whole year. A yearly
    # read of the monthly receives_ssi flag gives December alone.
    # MPP 44-101 treats a nonrecurring lump sum as property, and SSI spreads a
    # railroad lump sum over the year, so test receipt without the award.
    without_awards = without_railroad_lump_sums(person, period)
    receives_ssi = (without_awards("ssi", period) > 0) | (
        add(person, period, ["receives_ssi"]) > 0
    )
    receives_ssp = without_awards("ca_state_supplement_person", period) > 0
    return receives_ssi | receives_ssp


class ca_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "California CalWORKs assistance unit member"
    definition_period = YEAR
    default_value = True
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        child, parent, _, _ = parent_roles(person, period, parameters)
        # MPP 82-820.3 leaves out an adult who is neither a parent nor a parent's
        # spouse. A nonparent caretaker relative is optional (MPP 82-828.21).
        return ~(
            receives_ssi_or_ssp(person, period)
            | outside_family(person, period, child, parent)
            | person("ca_tanf_unaided_nonparent_caretaker", period)
        )
