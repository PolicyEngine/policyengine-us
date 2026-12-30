from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class me_ssp_spousal_living_allowance(Variable):
    value_type = float
    entity = Person
    label = "Maine SSP spousal living allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://web.archive.org/web/20170221181345id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-appendices-charts.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-12/section-144-332-12-5/",
        "https://web.archive.org/web/20260708003622id_/https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-App.-2025-101%20NSC_0.docx",
    )

    def formula(person, period, parameters):
        applicant = person("me_ssp_spousal_living_allowance_conditions_met", period)
        if not np.any(applicant):
            return 0
        category = person("me_ssp_payment_category", period)
        codes = category.possible_values
        at_home = (category == codes.LIVING_ALONE_OR_WITH_OTHERS) | (
            category == codes.HOUSEHOLD_OF_ANOTHER
        )
        p = parameters(period).gov
        resources = person("ssi_countable_resources", period.this_year)
        # Part 12 §5.1 requires strictly less than the individual SSI limit.
        below_limit = resources < p.ssa.ssi.eligibility.resources.limit.individual

        # Budget only the spouse at home. Part 12 §5.2's worked example
        # subtracts the federal exclusions and then Maine's disregard.
        countable = _apply_ssi_exclusions_monthly(
            person("ssi_earned_income", period),
            person("ssi_unearned_income", period),
            parameters,
            period,
        )
        ssp = p.states.me.dhhs.ssp
        disregard = ssp.disregard.individual[category]
        income = max_(countable - disregard, 0)
        poverty = np.ceil(p.hhs.fpg.first_person.CONTIGUOUS_US / MONTHS_IN_YEAR)
        eligible = applicant & at_home & below_limit & (income < poverty)

        # MC Rule 287 replaced Chart 3.11's fixed amount with the formula
        # now printed in Chart 3.9. Apply it from the first full month.
        if period.start < (2018, 9, 9):
            ssi_amount = ssp.fixed_spousal_living_allowance
        else:
            ssi_amount = poverty - p.ssa.ssi.amount.individual + disregard
        receives_ssi = person("ssi", period) > 0
        return eligible * where(receives_ssi, ssi_amount, poverty - income)
