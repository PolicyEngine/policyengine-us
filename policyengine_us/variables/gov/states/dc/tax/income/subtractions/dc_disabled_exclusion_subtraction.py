from policyengine_us.model_api import *


def disabled_exclusion(person, period, parameters, sources):
    """The D.C. Code 47-1803.02(a)(2)(V) exclusion, up to $10,000 of the income
    left after the other subtractions in sources."""
    p = parameters(period).gov.states.dc.tax.income.subtractions.disabled_exclusion
    # The law lists the ways to qualify with "or": a person "who has been
    # determined to have a permanent and total disability by the Social
    # Security Administration, is receiving Supplemental Security Income or
    # Social Security Disability, ...". It names no date, so any month of the
    # tax year counts.
    is_disabled = person("is_permanently_and_totally_disabled", period)
    gets_ssi_or_ssdi = any_month(
        person, period, ["ssi", "social_security_disability", "receives_ssi"]
    )
    # 47-863(a)(2): "the adjusted gross income of all persons residing in a
    # household". Each tax unit's federal AGI counts once, on its head, and a
    # dependent's own AGI is added, as federal AGI leaves it out. 47-863 dates
    # the income to the tax year before a property tax year; for this income
    # tax exclusion the same year's income is used.
    agi = person("is_tax_unit_head", period) * person.tax_unit(
        "adjusted_gross_income", period
    ) + person("dependent_adjusted_gross_income", period)
    income_eligible = person.household.sum(agi) < p.income_limit
    # The person's own income that no other D.C. subtraction already took.
    # Nothing in the law clearly allows the same income to be excluded twice.
    already_subtracted = add(
        person,
        period,
        [source for source in sources if source != "dc_disabled_exclusion_subtraction"],
    )
    own_income = person("irs_gross_income", period) - max_(0, already_subtracted)
    capped_income = clip(own_income, 0, p.amount)
    return (is_disabled | gets_ssi_or_ssdi) * income_eligible * capped_income


class dc_disabled_exclusion_subtraction(Variable):
    value_type = float
    entity = Person
    label = "DC disabled exclusion subtraction"
    unit = USD
    documentation = (
        "D.C. Code 47-1803.02(a)(2)(V): up to $10,000 of a disabled person's "
        "own income, if household adjusted gross income is less than "
        "$100,000. Own income is the person's federal gross income less what "
        "other D.C. subtractions already took, such as taxable Social "
        "Security, so no income is excluded twice. A tax "
        "unit dependent's income is on their own return, so their amount here "
        "is zero. The Social Security Administration's finding is read from "
        "is_permanently_and_totally_disabled. No input marks railroad "
        "retirement disability benefits, or federal or D.C. government "
        "disability payments, or household members who are tenants under a "
        "written lease for fair market value, whose income should not count."
    )
    definition_period = YEAR
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.02",
        # (a)(2): household adjusted gross income.
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-863",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/52926_D-40_12.21.21_Final_Rev011122.pdf#page=63",
        # More details on page 56.
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-40_Booklet_Final_blk_01_23_23_Ordc.pdf#page=55",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.dc.tax.income.subtractions.sources
        return disabled_exclusion(person, period, parameters, sources)
