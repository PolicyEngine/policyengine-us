from policyengine_us.model_api import *


class dependent_charitable_contributions_ald(Variable):
    value_type = float
    entity = Person
    label = "Dependent's above-the-line charitable deduction on their own return"
    unit = USD
    documentation = (
        "The 2020 above-the-line deduction for cash charitable contributions "
        "(26 U.S.C. 62(a)(22)) that a tax unit dependent takes on their own "
        "return for their own cash gifts to organizations described in "
        "section 170(b)(1)(A). The deduction is for an individual who does "
        "not itemize; the model gives every dependent the standard deduction "
        "on their own return, so none itemizes. The filer's "
        "charitable_contributions_ald leaves a dependent's gifts out. As "
        "there, gifts to supporting organizations and donor advised funds, "
        "which 62(f)(2) excludes, are not separate inputs and are counted."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        # CARES Act sec. 2204: 26 U.S.C. 62(a)(22) and 62(f).
        "https://www.govinfo.gov/content/pkg/PLAW-116publ136/pdf/PLAW-116publ136.pdf#page=65",
        # 2020 Instructions for Form 1040, Social Security Benefits
        # Worksheet, line 6: Form 1040 line 10b lowers modified AGI.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2020.pdf#page=31",
    )

    def formula(person, period, parameters):
        # Only in years that list it among above-the-line deductions, as for
        # the filer.
        if (
            "charitable_contributions_ald"
            not in parameters(period).gov.irs.ald.deductions
        ):
            return 0
        cap = parameters(period).gov.irs.ald.charitable_contributions.cap
        # A dependent who lives with their spouse files separately; any other
        # files as single. Reading the filer's filing status here would be
        # circular, since it depends on the dependent's gross income.
        lives_with_spouse = person("dependent_lives_with_spouse", period)
        cash_donations = person("resolved_charitable_cash_donations_50_pct", period)
        return min_(
            cash_donations,
            where(lives_with_spouse, cap["SEPARATE"], cap["SINGLE"]),
        )
