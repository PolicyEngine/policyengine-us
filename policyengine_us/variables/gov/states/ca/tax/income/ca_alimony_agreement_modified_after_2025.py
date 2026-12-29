from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.alimony_agreement_adopts_repeal import (
    alimony_under_old_rules,
)


class CAAlimonyModification(Enum):
    UNSPECIFIED = "Unspecified"
    YES = "Yes"
    NO = "No"


class ca_alimony_agreement_modified_after_2025(Variable):
    value_type = Enum
    possible_values = CAAlimonyModification
    default_value = CAAlimonyModification.UNSPECIFIED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.CA
    label = "California alimony agreement modified after 2025"
    documentation = (
        "Use divorce_year for the original agreement year. For an agreement "
        "made before 2026, enter NO each year from 2026 until a post-2025 "
        "modification takes effect, then YES for that year and each later "
        "year. Unspecified keeps federal treatment. Agreements made from "
        "2026 onward need no entry."
    )
    reference = "https://www.ftb.ca.gov/file/personal/income-types/alimony.html"


def ca_alimony_adjustment(tax_unit, period, parameters, amount):
    # Schedule CA (540), Part I, lines 2a and 19a. California retained
    # the old rules for instruments made and last modified before 2026.
    if period.start.year < 2019:
        return 0
    person = tax_unit.members
    eligible = ~alimony_under_old_rules(person, period, parameters)
    if period.start.year >= 2026:
        # The federal repeal election does not date the modification.
        modified = person("ca_alimony_agreement_modified_after_2025", period)
        eligible = (
            eligible
            & (person("divorce_year", period) < 2026)
            & (modified == modified.possible_values.NO)
        )
    filer = ~person("is_tax_unit_dependent", period)
    return tax_unit.sum(person(amount, period) * eligible * filer)
