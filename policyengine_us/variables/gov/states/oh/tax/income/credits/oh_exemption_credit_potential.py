from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)
from policyengine_us.variables.household.demographic.person.meets_irc_152_dependent_tests import (
    passes_irc_152_tests,
)


class oh_exemption_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ohio Exemption Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/ohio/2022/title-57/chapter-5747/section-5747-022/"
    )
    defined_for = StateCode.OH

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.oh.tax.income.credits.exemption

        # Modified adjusted gross income less exemptions (R.C. 5747.022).
        modified_agi = tax_unit("oh_modified_agi", period)
        personal_exemptions = tax_unit("oh_personal_exemptions", period)
        # Per tax form, amount can be negative
        modified_agi_less_exemptions = modified_agi - personal_exemptions
        # The statute pays the credit only below $30,000, not at it.
        amount_per_exemption = p.amount.calc(modified_agi_less_exemptions)

        count = tax_unit("exemptions_count", period)
        exemptions = count
        if period.start.year >= 2025:
            person = tax_unit.members
            failing = person("is_tax_unit_dependent", period) & ~passes_irc_152_tests(
                person, period, parameters
            )
            own = tax_unit("head_spouse_count_not_dependent_elsewhere", period)
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            excluded = unclaimable_unrelated_person(person, period, parameters)
            # An entered count may already leave out the dependents who fail.
            kept = own + tax_unit.sum(~head_or_spouse & ~failing & ~excluded)
            exemptions = count - min_(tax_unit.sum(failing), max_(0, count - kept))

        return amount_per_exemption * exemptions
