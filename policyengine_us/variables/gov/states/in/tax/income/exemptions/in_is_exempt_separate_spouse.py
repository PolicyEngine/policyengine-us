from policyengine_us.model_api import *


class in_is_exempt_separate_spouse(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Spouse listed for the Indiana separate-filer exemption"
    documentation = (
        "Whether this person is listed as a dependent on their spouse's "
        "separate return to claim Indiana's zero-AGI spouse allowance. "
        "Link the spouses in the same marital unit and report the listed "
        "spouse's federal AGI in spouse_separate_adjusted_gross_income."
    )
    reference = "https://www.in.gov/dor/files/ib117.pdf#page=2"
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)

        marital_unit = person.marital_unit.reference_entity.members_entity_id
        head = person("is_tax_unit_head", period)
        head_marital_unit = tax_unit.max(where(head, marital_unit, -1))
        is_head_partner = (marital_unit == head_marital_unit) & (
            person.marital_unit.nb_persons() == 2
        )
        return (
            separate
            & (spouse_agi == 0)
            & person("is_tax_unit_dependent", period)
            & ~head
            & is_head_partner
        )
