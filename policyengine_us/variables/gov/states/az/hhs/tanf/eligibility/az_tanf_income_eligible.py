from policyengine_us.model_api import *


class az_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF income eligible"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("az_tanf_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)

        # Test 1: Needy family test (income <= FPG rate * FPG)
        fpg_rate = spm_unit("az_tanf_fpg_rate", period)
        needy_family_test = countable_income <= fpg_rate * fpg
        # A.R.S. § 46-292(P)–(R). A nonapplying relative's income
        # enters only the family screen. Kinship foster cases are exempt.
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        if np.any(children):
            sources = parameters(period).gov.hhs.tanf.cash.income.sources
            if getattr(sources, "earned", None) is None:
                # Use the same historical source lists as the grant calculation.
                sources = parameters("2010-07-01").gov.hhs.tanf.cash.income.sources

            # § 46-292(P)(2) tests gross income before any grant deductions.
            # Sum annual cents to avoid rounding each monthly twelfth.
            year = period.this_year
            gross_cents = np.zeros(len(children), dtype=np.float64)
            for monthly, names in (
                ("tanf_gross_earned_income", sources.earned),
                ("tanf_gross_unearned_income", sources.unearned),
            ):
                reports = person.get_holder(monthly).get_input_periods(
                    person.simulation.branch_name
                )
                if period in reports:
                    reported = person(monthly, period).astype(np.float64)
                    gross_cents += np.rint(reported * 100) * MONTHS_IN_YEAR
                else:
                    for name in names:
                        amount = person(name, year).astype(np.float64)
                        gross_cents += np.rint(amount * 100)
            family_cents = spm_unit.sum(gross_cents)
            annual_fpg = spm_unit("spm_unit_fpg", year).astype(np.float64)
            rate = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit.non_parent
            limit_cents = np.floor(np.rint(annual_fpg * 100) * rate)
            foster = person("az_tanf_kinship_foster_child", period)
            foster_only = ~spm_unit.any(children & ~foster)
            needy_family_test = where(
                spm_unit.any(children),
                foster_only | (family_cents <= limit_cents),
                needy_family_test,
            )

        # Test 2: Payment standard test (income <= payment standard)
        payment_standard_test = countable_income <= payment_standard

        return needy_family_test & payment_standard_test
