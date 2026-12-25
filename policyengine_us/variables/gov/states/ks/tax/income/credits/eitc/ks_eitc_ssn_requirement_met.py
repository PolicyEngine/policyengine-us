from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class ks_eitc_ssn_requirement_met(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Kansas EITC Social Security number requirement met"
    definition_period = YEAR
    reference = (
        "https://www.ksrevenue.gov/pdf/ip21.pdf#page=8",
        "https://www.ksrevenue.gov/pdf/ip25.pdf#page=8",
    )
    documentation = (
        "Kansas requires a filer claiming its earned income tax credit to have "
        "a valid Social Security number for the entire year, and requires one "
        "for each individual claimed as a dependent and for a spouse on a "
        "joint return. An ITIN does not qualify."
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        # Kansas instructions (2021 to 2025), page 8: "Individuals claiming any
        # of the following income tax credits must have a valid Social
        # Security Number (SSN) for the entire year in which tax credits are
        # claimed. A valid SSN is also required for each individual being
        # claimed as a dependent, and spouse if married filing joint." The
        # instructions name no SSN type, so any SSN counts. Someone entered with
        # has_tin false has none, whatever their card type.
        person = tax_unit.members
        ssn_card_type = person("ssn_card_type", period)
        has_ssn = has_taxpayer_number(person, period) & (
            ssn_card_type != ssn_card_type.possible_values.NONE
        )
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_dependent = person("is_tax_unit_dependent", period)
        must_have_ssn = is_head_or_spouse | is_dependent
        return tax_unit.sum(must_have_ssn & ~has_ssn) == 0
