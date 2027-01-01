from policyengine_us.model_api import *


class FilingStatus(Enum):
    SINGLE = "Single"
    JOINT = "Joint"
    SEPARATE = "Separate"
    HEAD_OF_HOUSEHOLD = "Head of household"
    SURVIVING_SPOUSE = "Surviving spouse"


class filing_status(Variable):
    value_type = Enum
    entity = TaxUnit
    possible_values = FilingStatus
    default_value = FilingStatus.SINGLE
    definition_period = YEAR
    label = "Filing status for the tax unit"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Separation can make the taxpayer file separately only when it applies
        # to the tax unit head or spouse, not a dependent or other member.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_separated = tax_unit.any(is_head_or_spouse & person("is_separated", period))
        return select(
            [
                tax_unit("tax_unit_married", period),
                tax_unit("surviving_spouse_eligible", period),
                tax_unit("head_of_household_eligible", period),
                is_separated
                | (
                    tax_unit("files_apart_from_resident_spouse", period)
                    & (tax_unit("tax_unit_dependents", period) > 0)
                ),
            ],
            [
                FilingStatus.JOINT,
                FilingStatus.SURVIVING_SPOUSE,
                FilingStatus.HEAD_OF_HOUSEHOLD,
                FilingStatus.SEPARATE,
            ],
            default=FilingStatus.SINGLE,
        )
