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
        "tax_unit_role_input roles for every tax-unit member. Direct flags, "
        "including false, take precedence. Complete roles on a listed return "
        "fill matching missing flags of each kind entered that year. Use "
        "DEPENDENT for a qualifying sibling and SPOUSE for a minor spouse. "
        "It means a dependent of this tax unit's own filer. A person who files "
        "alone and is claimed by somebody else isn't one: enter "
        "claimed_as_dependent_on_another_return for them. If every adult in a "
        "tax unit is entered as a dependent, the oldest is still taken as the "
        "head, but the return leaves out their income and deductions. "
        "When somebody in a situation has a value for this variable, a person "
        "under 18 without one is still a dependent if their tax unit has "
        "somebody else who can file. A spouse flag, a supplied two-person "
        "marital unit or a joint return with fewer than two adults protects "
        "a spouse under 18. With an adult dependent on a joint return, a "
        "minor without roles becomes a dependent only if no pay counts or both "
        "filer flags are false. Ended pay cannot establish self-support. "
        "cohabitating_spouses includes separate filers. Neither is_married "
        "nor joint filing in a death year identifies a particular spouse. "
        "Enter is_tax_unit_head: true and is_tax_unit_spouse: true for the "
        "couple and is_tax_unit_dependent: true for each dependent. "
        "Only under 18 does a zero in the latest "
        "year entered for a kind of pay end earlier pay, and not on a joint "
        "return with fewer than two adults who aren't dependents. For lone adults "
        "any nonzero pay through this year counts. A related person is "
        "completed as a dependent if two adults in an entered two-person marital "
        "unit, or two people with true head and spouse flags, file the return. "
        "That covers minors with pay and, on a listed tax unit, an adult who is "
        "younger than one of the two and has no pay, is under 19, is under 24 and "
        "a full-time student, or from 2018 has less pay than the two together. It "
        "covers an adult at least as old as both spouses only if a spouse has "
        "pay and the adult has neither pay nor one of the other incomes listed "
        "in tools/tax_unit_roles.py entered for the year. Someone "
        "with too much income to be a dependent is completed too, so their pay "
        "and payments leave the couple's return, and the credits test that income. "
        "Anybody claimed elsewhere or with an entered filer support share of at "
        "most half is left out. A couple entered as the filer's parents isn't "
        "taken for the filers. "
        "Any other minor with pay needs both head and spouse flags false for "
        "automatic completion. No dependent flag is "
        "added for a child claimed elsewhere who did not live with the filer "
        "more than half the year, or for an unrelated child who did not live "
        "there all year or whose entered filer support share is positive and "
        "at most half without a multiple support agreement. Enter "
        "is_tax_unit_dependent: false for other exclusions. Monthly ages alone "
        "cannot settle a yearly role across age 18. For a dependent turning "
        "18, supply age and is_tax_unit_dependent: true. Enter true for "
        "other adult dependents and other dependents with pay."
    )

    def formula(person, period, parameters):
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        return ~head & ~spouse
