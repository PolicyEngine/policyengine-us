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
        "somebody else who can file. A spouse flag, a supplied two-person "
        "marital unit or a joint return with fewer than two adults protects "
        "a spouse under 18. With adult dependents on a joint return and no "
        "marital units, the model pairs one nondependent adult with a person "
        "without roles whose yearly age is 16 or 17 only if everyone else "
        "is explicitly a dependent and the person's parent IDs don't name the "
        "adult. cohabitating_spouses allows the same guess, which makes the "
        "calculated filing status joint, only if someone has a head entry that "
        "year, the adult has none, nobody has a spouse or filing status entry "
        "that year and no other tax unit shares the home. If the adult is "
        "entered as the head, living together does not make the status joint. "
        "Enter is_tax_unit_spouse: true "
        "or filing_status: JOINT. Only under 18 does a zero in the latest "
        "year entered for a kind of pay end earlier pay. For lone adults "
        "any nonzero pay through this year counts. A minor with pay needs "
        "both head and spouse flags false for automatic completion. No dependent flag is "
        "added for a child claimed elsewhere who did not live with the filer "
        "more than half the year, or for an unrelated child who did not live "
        "there all year or whose entered filer support share is positive and "
        "at most half without a multiple support agreement. Enter "
        "is_tax_unit_dependent: false for other exclusions. Monthly ages alone "
        "cannot settle a yearly role across age 18. For a dependent turning "
        "18, supply age and is_tax_unit_dependent: true. Enter true for "
        "adult dependents and other dependents with pay."
    )

    def formula(person, period, parameters):
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        return ~head & ~spouse
