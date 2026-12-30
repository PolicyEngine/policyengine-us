from policyengine_us.model_api import *
from policyengine_core.errors import VariableNotFoundError


class medicaid_postpartum_renewal_month(Variable):
    value_type = int
    entity = Person
    label = "First month after a protected postpartum award in the assessment year"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_16",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=5",
    )
    documentation = "Report the first month after the award if known. Zero means no documented award. Thirteen means protection runs through December. A supplied monthly category takes precedence. Without a dated decision or a known end of protection retain annual coverage."

    def formula(person, period, parameters):
        # The underlying annual model can supply a calendar end or only
        # the current pregnancy indicator. Do not invent an end date.
        try:
            last = person("medicaid_postpartum_last_month", period)
        except VariableNotFoundError as error:
            if error.variable_name != "medicaid_postpartum_last_month":
                raise
            return 0
        due = (last > 0) & ~person("is_pregnant", period)
        if not due.any():
            return 0
        category = person("medicaid_category", period)
        previous = person("medicaid_postpartum_original_group", period)
        state = person.household("state_code_str", period)
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.pregnant
        retained = (category == category.possible_values.PREGNANT) | (
            (category != category.possible_values.NONE)
            & (category == previous)
            & (p.postpartum_coverage[state] == 365)
        )
        return where(due & retained, last + 1, 0)
