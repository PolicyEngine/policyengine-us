from policyengine_us.model_api import *


class me_childless_eitc_age_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "In the Maine childless EITC age expansion cohort"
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
        # before the close of the tax year. A tax unit that meets the federal
        # age test already qualifies on age grounds without the expansion.
        p = parameters(period).gov.states.me.tax.income.credits.eitc

        person = tax_unit.members
        # From 2021 a child with an ITIN counts (§ 5219-S(7)).
        no_qualifying_children = tax_unit("me_eitc_child_count", period) == 0

        age = person("age", period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        in_maine_age_range = (
            (age >= p.eligibility.age.min)
            & (np.floor(age) <= p.eligibility.age.max)
            & is_head_or_spouse
        )

        # In 2021, specified students had a higher federal minimum age.
        federal_age = parameters.gov.irs.credits.eitc.eligibility.age
        federal_min_age = where(
            person("is_full_time_student", period),
            federal_age.min_student(period),
            federal_age.min(period),
        )
        meets_federal_age = (
            (age >= federal_min_age)
            & (np.floor(age) <= federal_age.max(period))
            & is_head_or_spouse
        )
        return (
            no_qualifying_children
            & tax_unit.any(in_maine_age_range)
            & ~tax_unit.any(meets_federal_age)
        )
