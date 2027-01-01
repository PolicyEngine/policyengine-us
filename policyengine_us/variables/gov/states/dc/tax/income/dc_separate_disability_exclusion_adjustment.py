from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.tax.income.subtractions.dc_disabled_exclusion_subtraction import (
    disabled_exclusion,
)


class dc_separate_disability_exclusion_adjustment(Variable):
    value_type = float
    entity = Person
    label = "DC disability exclusion adjustment when spouses file separately on the same return"
    unit = USD
    documentation = (
        "For the head and spouse of a joint federal return, the amount added "
        "to their DC AGI when they file separately on the same DC return. "
        "Married filers must file a joint return to claim the Form D-2440 "
        "exclusion, so it is added back. Income it had taken can then count "
        "towards the $10,000 exclusion of D.C. Code 47-1803.02(a)(2)(V), so "
        "any rise in that exclusion is taken off. The joint DC computation "
        "does not use this adjustment."
    )
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = (
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D-2440_Form_012626.pdf#page=1",
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.02",
    )

    def formula(person, period, parameters):
        filing_status = person.tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        filer = person("is_tax_unit_head_or_spouse", period)
        sources = parameters(period).gov.states.dc.tax.income.subtractions.sources
        if "dc_disability_exclusion" not in sources:
            return 0
        added_back = person("dc_disability_exclusion", period)
        other_exclusion = "dc_disabled_exclusion_subtraction"
        # A reform can take the $10,000 exclusion away, so it can't rise.
        if (
            other_exclusion in sources
            and not person.entity.get_variable(other_exclusion).is_neutralized
        ):
            without_d2440 = [s for s in sources if s != "dc_disability_exclusion"]
            rise = disabled_exclusion(
                person, period, parameters, without_d2440
            ) - disabled_exclusion(person, period, parameters, sources)
            added_back = added_back - rise
        return joint * filer * added_back
