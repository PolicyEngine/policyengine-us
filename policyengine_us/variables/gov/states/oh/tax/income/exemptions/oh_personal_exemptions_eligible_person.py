from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person.meets_irc_152_dependent_tests import (
    passes_irc_152_tests,
)


class oh_personal_exemptions_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Ohio Exemption Credit"
    definition_period = YEAR
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5747.025",
        "https://codes.ohio.gov/ohio-revised-code/section-5747.01",
        "https://tax.ohio.gov/static/forms/ohio_individual/individual/2021/pit-it1040-booklet.pdf#page=14",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        # The personal exemption is provided for the head and spouse
        # if they are not claimed as a dependent elsewhere
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        dependent_on_another_return = person(
            "claimable_as_dependent_on_another_return", period
        )
        # The personal exemption is also provided to dependents, but a return
        # on which the filer (or, if joint, either spouse) can be claimed as a
        # dependent has none (IRC 152(b)(1)).
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        if period.start.year >= 2025:
            # An entry for another adult can leave an unflagged relative
            # with a false dependent flag. Respect an explicit opt-out.
            claimed = person("is_tax_unit_dependent", period) | ~reported(
                person, "is_tax_unit_dependent", period
            )
            dependent = (
                ~head_or_spouse
                & claimed
                & passes_irc_152_tests(person, period, parameters)
                & ~dependent_filer
            )
        else:
            dependent = (
                person("meets_irc_152_dependent_tests", period) & ~dependent_filer
            )
        return (~dependent_on_another_return & head_or_spouse) | dependent
