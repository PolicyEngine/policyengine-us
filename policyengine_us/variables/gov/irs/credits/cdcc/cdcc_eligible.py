from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class is_cdcc_eligible(Variable):
    value_type = bool
    entity = Person
    label = "CDCC-eligible"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#b-1",
        "https://uscode.house.gov/us/usc/t26/s21/#e-5",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
        # Publication 503, Who Is a Qualifying Person?
        "https://www.irs.gov/pub/irs-prior/p503--2025.pdf#page=3",
    )

    def formula(person, period, parameters):
        age = person("age", period)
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
        # Section 21(b)(1)(B)-(C) requires a shared home for more than
        # half the year. Either spouse can be the care recipient. Living
        # apart throughout July-December rules out a majority of the year.
        resident = person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        unit = person.simulation.tax_unit
        name = "eitc_spouses_lived_apart_last_six_months"
        apart = reported(unit, name, period) & unit(name, period)
        nonresident_spouse = unit.any(person("is_tax_unit_spouse", period) & ~resident)
        spouse = head_or_spouse & married & ~unit.project(apart | nonresident_spouse)
        qualifies_by_disability = disabled & ((is_dependent & resident) | spouse)
        return qualifies_by_age | qualifies_by_disability
