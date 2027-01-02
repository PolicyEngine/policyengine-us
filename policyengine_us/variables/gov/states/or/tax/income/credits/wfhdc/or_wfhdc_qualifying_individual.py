from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class or_wfhdc_qualifying_individual(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying individual for the Oregon Working Family Household and Dependent Care Credit"
    definition_period = YEAR
    reference = (
        # PDF pages 1-2
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-wfhdc-inst_101-195-1_2025.pdf#page=1",
        "https://law.justia.com/codes/oregon/2021/volume-08/chapter-315/section-315-264/",
        "https://www.law.cornell.edu/uscode/text/26/21#b_1",
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.credits.wfhdc
        # ORS 315.264 takes the qualifying individuals of IRC 21(b)(1): a
        # child dependent (a return on which a filer can be claimed has no
        # dependents, IRC 152(b)(1)); a disabled dependent, determined without
        # regard to 152(b)(1); and a disabled spouse. Schedule OR-WFHDC:
        # "the word 'you' also refers to your spouse", so on a joint return
        # either spouse can be the other's qualifying individual.
        age = person("age", period)
        disabled = person("is_disabled", period)
        # Schedule OR-WFHDC, "Disability": incapable of self-care is the test.
        # is_disabled alone keeps counting, because a blank can't tell.
        dependent = person("is_tax_unit_dependent", period)
        if period.start.year >= 2016:
            disabled = disabled | person("is_incapable_of_self_care", period)
            # IRC 21(b)(1), (e)(5): a dependent must live with the filer for more
            # than half of the year, so a noncustodial parent's child doesn't count.
            resident = person(
                "eitc_child_lived_with_taxpayer_more_than_half_year", period
            )
            dependent = dependent & resident
        filer = person("is_tax_unit_head_or_spouse", period)
        married = person.tax_unit("tax_unit_married", period)
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        child_candidate = dependent
        if period.start.year >= 2016:
            # IRC 21(e)(5) and Schedule OR-WFHDC line 12 retain a custodial
            # parent's child even when the other parent claims the exemption.
            released = (
                ~filer
                & person("claimed_as_dependent_on_another_return", period)
                & resident
            )
            # Care before the thirteenth birthday qualifies under IRC 21(b)(1).
            age = each_age_in_month(person, period.first_month)
            child_candidate = (dependent | released) & person(
                "is_related_to_head_or_spouse", period
            )
        child = child_candidate & (age <= p.child_age_limit) & ~dependent_filer
        disabled_dependent = dependent & disabled
        disabled_spouse = filer & disabled & married
        return child | disabled_dependent | disabled_spouse
