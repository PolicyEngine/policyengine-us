from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
<<<<<<< ca6e94853de9369ddc83b95f79373215f65932a7
    medicaid_child_income_eligible,
=======
    medicaid_child_income_limit,
    medicaid_income_eligible,
>>>>>>> 20a2bd7f49e1b1bd34532465a792040caa2ce311
)


class is_infant_for_medicaid_fc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid infant financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.118",
        # Page 1: the 138%/266%/322% FPL monthly dollar table.
        "https://www.dhcs.ca.gov/services/HACCP/Documents/Program-Income-Eligibility-Comparison2025.pdf#page=1",
        # Page 2: footnotes 3-4 defining the inclusive "up to 266%" and
        # "above 266%" income bands.
        "https://www.dhcs.ca.gov/services/HACCP/Documents/Program-Income-Eligibility-Comparison2025.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.infant

        state_code = person.household("state_code_str", period)  # e.g. "CA", "NY"
        income_limit = p.income_limit[state_code]
<<<<<<< ca6e94853de9369ddc83b95f79373215f65932a7
        return medicaid_child_income_eligible(person, period, parameters, income_limit)
=======
        in_iowa = state_code == "IA"
        if in_iowa.any():
            # Use Iowa's year-end schedule for this annual income test.
            # CMS IA-25-0019 took effect April 1, 2025.
            year_end = parameters(period.stop).gov.hhs.medicaid.eligibility.categories
            income_limit = where(in_iowa, year_end.infant.income_limit.IA, income_limit)

        income_limit = medicaid_child_income_limit(person, period, p, income_limit)
        return medicaid_income_eligible(
            person, period, parameters, income_limit, florida_category="infant"
        )
>>>>>>> 20a2bd7f49e1b1bd34532465a792040caa2ce311
