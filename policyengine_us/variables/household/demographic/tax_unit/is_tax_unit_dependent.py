from policyengine_us.model_api import *


class is_tax_unit_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a dependent in the tax unit"
    definition_period = YEAR
    documentation = (
        "Whether this person is a dependent in their tax unit. Tax-unit membership "
        "alone does not establish dependency. Without explicit roles, a member aged "
        "18 or older can be inferred as the spouse. Supplying filing_status alone, "
        "including SINGLE or HEAD_OF_HOUSEHOLD, does not prevent spouse inference. "
        "Supply is_tax_unit_dependent for the dependent, or provide complete "
        "tax_unit_role_input roles for every tax-unit member. "
        "It means a dependent of this tax unit's own filer. A person who files "
        "alone and is claimed by somebody else isn't one: enter "
        "claimed_as_dependent_on_another_return for them. If every adult in a "
        "tax unit is entered as a dependent, the oldest is still taken as the "
        "head, but the return leaves out their income and deductions. "
        "When somebody in a situation has a value for this variable, a person "
        "under 18 without one is still a dependent if their tax unit has "
        "somebody else who can file, unless the minor has pay or a spouse; "
        "enter false for a minor who files alone. An adult or a minor with "
        "pay without a value isn't a dependent then, so enter true for each "
        "of them who is one."
    )

    def formula(person, period, parameters):
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        return ~head & ~spouse
