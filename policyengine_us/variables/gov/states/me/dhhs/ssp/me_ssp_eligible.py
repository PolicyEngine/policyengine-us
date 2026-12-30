from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.me.dhhs.ssp.me_ssp_excess_income import (
    _cash_income,
    _separate_spouse_tests,
)


def _couple_rate_applies(person, period):
    # Select the budget before testing income. Both spouses must meet
    # SSI's nonfinancial and resource tests and share a payment category.
    year = period.this_year
    joint = person("ssi_claim_is_joint", year)
    categorical = person("is_ssi_eligible", period)
    both = _ssi_couple_total(person, year, categorical.astype(int)) == 2
    category = person("me_ssp_payment_category", period)
    spouse = _ssi_spouse_index(person, year)
    same_category = category == category[np.maximum(spouse, 0)]
    return joint & both & same_category


class me_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Maine State Supplemental Income Program"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://web.archive.org/web/20250208114502id_/https://www.maine.gov/sos/cec/rules/10/144/144c332.docx",
        "https://web.archive.org/web/20250414195844id_/https://www.maine.gov/sos/sites/maine.gov.sos/files/content/assets/144c332-appendices-charts.docx",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-2025-101%20%28AMD%29_0.docx",
        "https://legislature.maine.gov/statutes/22/title22sec3271.html",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/me.html",
    )

    def formula(person, period, parameters):
        # Part 11 covers SSI recipients AND people who would qualify for
        # SSI except for income (Chart 3.6's State Supplement-only path).
        # `is_ssi_eligible` checks aged/blind/disabled, resource, and
        # immigration but NOT income, so it captures both groups. The
        # but-for-citizenship pathway is not modeled because we don't
        # track the 8/96 immigration category at the moment.
        categorically_eligible = person("is_ssi_eligible", period)
        category = person("me_ssp_payment_category", period)
        in_qualifying_category = category != category.possible_values.NONE
        # Part 7 §§3.1 and 4.1 require income *below* the state standard.
        p = parameters(period).gov.states.me.dhhs.ssp
        individual = p.amount.individual[category] + p.disregard.individual[category]
        couple = p.amount.couple[category] + p.disregard.couple[category]
        limit = where(_couple_rate_applies(person, period), couple / 2, individual)
        within_limit = person("me_ssp_excess_income", period) < limit
        # Part 7 section 4.1(II)(C) tests combined income against the
        # full standard for two. Part 11 still pays one individual benefit.
        separate_tests = _separate_spouse_tests(person, period)
        if np.any(separate_tests):
            combined = _cash_income(
                person, period, parameters, include_ineligible_spouse=True
            )
            combined_limit = person("ssi_amount_if_eligible", period) + couple
            within_limit = within_limit & (
                ~separate_tests | (combined < combined_limit)
            )
        ordinary = categorically_eligible & in_qualifying_category & within_limit
        # Part 12 §5.1 waives the age, blindness and disability test for
        # the spouse at home, who is budgeted separately from the resident.
        return ordinary | (person("me_ssp_spousal_living_allowance", period) > 0)
