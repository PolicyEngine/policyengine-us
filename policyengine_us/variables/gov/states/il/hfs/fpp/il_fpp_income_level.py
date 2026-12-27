from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    filer_social_security_addition,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class il_fpp_income_level(Variable):
    value_type = float
    entity = Person
    label = "Illinois Family Planning Program income level"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=146077",
        "https://hfs.illinois.gov/medicalclients/familyplanning.html",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-G/section-435.603",
        "https://uscode.house.gov/us/usc/t26/s36B/",
        # "the person who has the legal right to receive the benefits"
        "https://www.irs.gov/publications/p915",
    )
    documentation = (
        "The applicant's own Medicaid MAGI as a share of the federal poverty "
        "guideline for two people. A married applicant's untaxed Social "
        "Security counts in full and a spouse's doesn't count. Income "
        "excluded under section 911 is entered for the whole return, so it "
        "counts for a person who files alone and is left out for a couple, "
        "whose entry doesn't say which spouse earned it."
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # IDHS MR #22.28 and 42 CFR 435.603(k) use the applicant's own
        # Medicaid MAGI, not household income or unmodified AGI.
        income = person("medicaid_magi_person", period)

        # medicaid_magi_person divides some amounts of the return equally
        # between spouses. Take those halves out again.
        additions = parameters(period).gov.hhs.medicaid.income.modification
        equal_share = filer_share(person, period, person.filled_array(0.0))
        if "tax_exempt_social_security" in additions:
            # Each person's benefits are their own (IRS Publication 915). A
            # dependent's are already in medicaid_magi_person.
            dependent = magi_dependents(person, period)
            shared = filer_social_security_addition(person.tax_unit, period, dependent)
            untaxed = max_(
                0,
                person("social_security", period)
                - person("taxable_social_security", period),
            )
            income = income - shared * equal_share + where(dependent, 0, untaxed)
        if "section_911_excluded_income" in additions:
            # No entry says which spouse earned the excluded income.
            filers = person.tax_unit.sum(~person("is_tax_unit_dependent", period))
            excluded = person.tax_unit("section_911_excluded_income", period)
            income = income - where(filers > 1, excluded * equal_share, 0)

        # Fixed household size of 2 per IL FPP policy
        p = parameters(period).gov.states.il.hfs.fpp.eligibility

        # Calculate FPG using fixed household size
        state_group = person.household("state_group_str", period)
        fpp_fpg = fpg(p.household_size, state_group, period, parameters)

        # Return income as fraction of FPL
        return income / fpp_fpg
