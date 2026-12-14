from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import (
    eitc_section_911_eligible,
    has_eitc_qualifying_child,
)


class federal_eitc_without_age_minimum(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal EITC without age minimum"
    unit = USD
    documentation = "The federal EITC with the minimum age condition ignored; the maximum age condition and the bar on a childless filer who can be claimed as a dependent still apply, as do the federal marital and section 911 requirements."
    definition_period = YEAR
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-704&enactments=false",
        # PDF pages 6, 17–18.
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=6",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=22",
    )
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        # Per Md. Code Tax-Gen. § 10-704(c)(3), childless filers claim the
        # state EITC as if the federal § 32 minimum-age requirement did not
        # apply. Recompose the federal EITC without the minimum age; the
        # maximum age in § 32(c)(1)(A)(ii)(II) and other federal § 32 rules
        # (investment income, SSN) still apply.
        person = tax_unit.members
        has_child = has_eitc_qualifying_child(tax_unit, period)
        # Read by path so state reforms can branch on age limits.
        eligibility = parameters.gov.irs.credits.eitc.eligibility
        max_age = eligibility.age.max(period)
        is_filer_or_spouse = ~person("is_tax_unit_dependent", period)
        # The federal parameter is the oldest eligible age in completed years.
        below_max_age = np.floor(person("age", period)) <= max_age
        # § 10-704(c)(3)(i) computes the credit of an individual without a
        # qualifying child without "1. the minimum age requirement" or "2.
        # the limitation under § 32(m)". This formula drops only the minimum
        # age; filer_has_ssn below still applies § 32(m). The other § 32
        # rules stay, so a childless filer must still be "otherwise eligible
        # for the federal credit": § 32(c)(1)(A)(ii)(III) bars a childless
        # return on which the filer (or, if joint, either spouse) can be
        # claimed as a dependent, unless the would-be claimant meets the
        # filing exception (Publication 596). This reads the same helper as
        # eitc_demographic_eligible.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        childless_eligible = (
            tax_unit.any(below_max_age & is_filer_or_spouse) & ~filer_is_dependent
        )
        demographic_eligible = has_child | childless_eligible
        # Former IRC 32(c)(1)(F) barred a parent if no qualifying child
        # could be counted. From 2021, identification affects only the
        # amount under 32(c)(3)(D), and the parent faces no age test.
        if eligibility.qualifying_child_without_identification_bar(period):
            no_child_counted = tax_unit("eitc_child_count", period) == 0
            demographic_eligible &= ~(has_child & no_child_counted)
        phased_in = tax_unit("eitc_phased_in", period)
        maximum = tax_unit("eitc_maximum", period)
        reduction = tax_unit("eitc_reduction", period)
        investment_eligible = tax_unit("eitc_investment_income_eligible", period)
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)
        section_911_eligible = eitc_section_911_eligible(tax_unit, period)
        marital_eligible = tax_unit("eitc_marital_eligible", period)
        return (
            min_(phased_in, max_(0, maximum - reduction))
            * investment_eligible
            * filer_has_ssn
            * demographic_eligible
            * section_911_eligible
            * marital_eligible
        )
