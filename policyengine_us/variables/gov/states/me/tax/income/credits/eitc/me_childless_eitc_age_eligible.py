from policyengine_us.model_api import *


class me_childless_eitc_age_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "In the Maine childless EITC age expansion cohort"
    documentation = (
        "A filer without a qualifying child whom 36 M.R.S. § 5219-S(6) adds to "
        "the eligible individuals: the filer or, on a joint return, either "
        "spouse is 18 to 24, and neither meets the federal EITC age test."
    )
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
        # American Rescue Plan Act § 9621.
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150",
    )
    defined_for = StateCode.ME

    def formula(tax_unit, period, parameters):
        # 36 M.R.S. Sec. 5219-S(6) extends "eligible individual" to a filer
        # without a qualifying child who is at least 18 and has not attained 25
        # before the close of the tax year. A filer in that range who meets the
        # federal age test is already eligible under Sec. 32(c)(1) and needs no
        # expansion. This variable flags the rest: the added cohort, whose
        # credit Sec. 5219-S(5) computes as if they were federally eligible.
        p = parameters(period).gov.states.me.tax.income.credits.eitc

        person = tax_unit.members
        # From 2021, § 5219-S(7) counts an ITIN child for a federal filer.
        no_qualifying_children = tax_unit("me_eitc_child_count", period) == 0

        age = person("age", period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # "Has not attained 25" holds until the 25th birthday, so compare
        # completed years: a filer aged 24.5 is in the range.
        in_maine_age_range = (
            (age >= p.eligibility.age.min)
            & (np.floor(age) <= p.eligibility.age.max)
            & is_head_or_spouse
        )

        return (
            no_qualifying_children
            & tax_unit.any(in_maine_age_range)
            & ~tax_unit("eitc_childless_age_eligible", period)
        )
