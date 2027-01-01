from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


def ny_dependent_exemption_count(tax_unit, period, *, reform=None):
    # Tax Law 616(a) covers every IRC 151(c) dependent, including qualifying
    # relatives outside the child count. Count older dependent children once.
    person = tax_unit.members
    child = person("is_child_dependent", period)
    qualifying_relative = person("is_qualifying_relative_dependent", period)
    relative = qualifying_relative & fails_child_relationship_test(person, period)
    # Tax Law 607(a) leaves out the 2020 federal deduction that can bring a
    # relative, or an older child, under the gross income limit.
    federal_only = qualifying_relative & ~person(
        "ny_qualifying_relative_dependent", period
    )
    if reform is None:
        # The baseline accepts a supplied aggregate child count.
        count = tax_unit("tax_unit_child_dependents", period) + tax_unit.sum(
            relative & ~child
        )
        count = max_(0, count - tax_unit.sum(federal_only))
    else:
        # The reform counts individual dependents, including when an
        # aggregate child count was supplied independently.
        eligible = (child | relative) & ~federal_only
        if reform.age_limit.in_effect:
            eligible &= person("age", period) < reform.age_limit.threshold
        count = tax_unit.sum(eligible)
    # IRC 152(b)(1) bars dependents of a claimable filer or joint spouse.
    dependent_filer = tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    return where(dependent_filer, 0, count)


class ny_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/616",
        "https://www.nysenate.gov/legislation/laws/TAX/607",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        count_dependents = ny_dependent_exemption_count(tax_unit, period)
        dependent_exemption = parameters(
            period
        ).gov.states.ny.tax.income.exemptions.dependent
        return dependent_exemption * count_dependents
