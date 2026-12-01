from policyengine_us.model_api import *
from policyengine_us.tools.childcare_inputs import childcare_input_mask


class is_cdcc_eligible(Variable):
    value_type = bool
    entity = Person
    label = "CDCC-eligible"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/21#b_1",
        "https://www.law.cornell.edu/uscode/text/26/21#e_5",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
        # Publication 503, Who Is a Qualifying Person?
        "https://www.irs.gov/pub/irs-prior/p503--2025.pdf#page=3",
        "https://www.irs.gov/pub/irs-pdf/i2441.pdf#page=1",
    )

    def formula(person, period, parameters):
        age = person("age", period)
        monthly_ages = cdcc_monthly_ages(person, period, age)
        if monthly_ages is not None:
            colorado = person.household("state_code", period) == StateCode.CO
            reimbursed = person.spm_unit("co_ccap_subsidy", period, options=[ADD]) > 0
            age = where(colorado & reimbursed, np.minimum.reduce(monthly_ages), age)
        return cdcc_eligible_at_age(person, period, parameters, age)


def cdcc_monthly_ages(person, period, annual_age):
    months = period.get_subperiods(MONTH)
    supplied = [childcare_input_mask(person, "monthly_age", month) for month in months]
    if not any(np.any(mask) for mask in supplied):
        return None
    return [
        where(mask, person("monthly_age", month), annual_age)
        if np.any(mask)
        else annual_age
        for month, mask in zip(months, supplied)
    ]


def cdcc_eligible_at_age(person, period, parameters, age):
    is_dependent = person("is_tax_unit_dependent", period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    p = parameters(period).gov.irs.credits.cdcc.eligibility
    # Subsection (b)(1)(A): a dependent under age 13. Under 21(e)(5), a
    # child of divorced or separated parents is the custodial parent's
    # qualifying individual even when the noncustodial parent claims the
    # dependent, so any under-age member other than the head or spouse
    # qualifies.
    # A child qualifies only as the filer's dependent ("Your qualifying
    # child who is your dependent", Publication 503), and under IRC
    # 152(b)(1) a return on which the filer (or, if joint, either spouse)
    # can be claimed as a dependent has no dependents. The model has no
    # input for an IRC 152(e) release, so the 21(e)(5) child of a
    # custodial parent who can be claimed is not kept.
    filer_is_dependent = person.tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    qualifies_by_age = ~head_or_spouse & (age < p.child_age) & ~filer_is_dependent
    # Subsections (b)(1)(B) (dependent) and (b)(1)(C) (spouse). Subsection
    # (b)(1)(B) determines dependency "without regard to subsections
    # (b)(1), (b)(2), and (d)(1)(B)" of section 152, so a disabled person
    # still qualifies when the filer can be claimed as a dependent.
    disabled = person("is_incapable_of_self_care", period)
    married = person.tax_unit("tax_unit_married", period)
    qualifies_by_disability = disabled & (is_dependent | (head_or_spouse & married))
    return qualifies_by_age | qualifies_by_disability
