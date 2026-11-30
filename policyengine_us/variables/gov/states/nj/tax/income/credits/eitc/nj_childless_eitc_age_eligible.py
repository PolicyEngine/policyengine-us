from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import elects_section_911_exclusion


class nj_childless_eitc_age_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New Jersey Eligible for EITC"
    documentation = (
        "Eligible for the New Jersey EITC as a filer without a qualifying child "
        "who is at least 18, fails the federal age requirements, and meets the "
        "federal identification, investment income, adjusted gross income and "
        "section 911 requirements. nj_eitc also requires a positive federal "
        "credit recomputed without the age test."
    )
    definition_period = YEAR
    reference = (
        # P.L. 2021, c.130, section 1a(4): the filer "shall meet all
        # qualifications, except for the minimum or maximum age, for the
        # federal earned income tax credit".
        "https://pub.njleg.state.nj.us/Bills/2020/PL21/130_.HTM",
        # PDF pages 6, 17–18.
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=6",
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150",
        # 2025 NJ-1040 instructions, line 58.
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=44",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # P.L.2021, c.130 waives only the federal minimum and maximum ages,
        # so the unit must still meet the federal marital condition in
        # IRC 32(d), and New Jersey's own bar on married separate filers in
        # section 1a.(3).
        marital_eligible = tax_unit("eitc_marital_eligible", period)
        nj_separate_filer_eligible = tax_unit("nj_eitc_separate_filer_eligible", period)
        person = tax_unit.members
        # A qualifying child without an SSN is left out of the federal
        # amount, but can establish federal eligibility from 2021.
        has_qualifying_child = tax_unit.any(person("is_eitc_qualifying_child", period))
        child_count = tax_unit("eitc_child_count", period)
        no_qualifying_children = (child_count == 0) & ~has_qualifying_child

        p = parameters(period).gov.states.nj.tax.income.credits.eitc

        # Check if the filer meets NJ EITC age requirements. The age test
        # applies to the filer or, on a joint return, either spouse, never to
        # a dependent (IRC 32(c)(1)(A)(ii)(II)).
        age = person("age", period)
        is_filer_or_spouse = ~person("is_tax_unit_dependent", period)
        age_eligible = (age >= p.eligibility.age.min) & is_filer_or_spouse

        # Section 1a(4) reaches only a filer who "is ineligible to claim the
        # federal earned income tax credit due to age requirements": no filer
        # or spouse meets the federal minimum and maximum ages, as tested in
        # eitc_demographic_eligible. A childless filer who meets them gets 40%
        # of the federal credit, not the age-path amount.
        # Relative parameter reference break branching in some states that
        # modify EITC age limits.
        federal_age = parameters.gov.irs.credits.eitc.eligibility.age
        student = person("is_full_time_student", period)
        federal_min_age = where(
            student, federal_age.min_student(period), federal_age.min(period)
        )
        # The federal maximum is the oldest eligible age in completed years.
        meets_federal_age = (age >= federal_min_age) & (
            np.floor(age) <= federal_age.max(period)
        )
        federal_age_ineligible = ~tax_unit.any(meets_federal_age & is_filer_or_spouse)

        # IRC 32(c)(1)(E) and 32(m): the filer and any spouse need a social
        # security number valid for the EITC. New Jersey waives only the age
        # requirements.
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)

        # Section 32(c)(1)(C): a filer who claims the benefits of section 911
        # fails a federal qualification other than age.
        claims_section_911 = elects_section_911_exclusion(tax_unit, period)

        # Section 32(c)(1)(A)(ii)(III): without a qualifying child, the filer
        # must not be a dependent of another taxpayer, and on a joint return
        # neither spouse may be, unless the would-be claimant files only for a
        # refund (Publication 596), as for the federal credit.
        dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # The NJ-1040 line 58 instructions say "You are not listed as a
        # dependent on another tax return"; section 1a(4) states no listing
        # condition, so this formula applies the federal test alone.

        return (
            marital_eligible
            & nj_separate_filer_eligible
            & no_qualifying_children
            & tax_unit.any(age_eligible)
            & federal_age_ineligible
            & filer_has_ssn
            & tax_unit("nj_eitc_income_eligible", period)
            & ~claims_section_911
            & ~dependent_elsewhere
        )
