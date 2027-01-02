from policyengine_us.model_api import *


class ny_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New York TANF income eligible"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://otda.ny.gov/policy/directives/1997/ADM/97_ADM-23.pdf#page=3",
        "https://otda.ny.gov/policy/directives/2022/ADM/22-ADM-11.pdf#page=2",
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://dos.ny.gov/system/files/documents/2023/05/051023.pdf#page=28",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ny.otda.tanf

        # Needs test (always applies)
        countable_income = spm_unit("ny_tanf_countable_income", period)
        need_standard = spm_unit("ny_tanf_need_standard", period)
        needs_test_eligible = countable_income < need_standard

        # Gross income test (only applies pre-October 2022)
        gross_income_eligible = spm_unit("ny_tanf_gross_income_eligible", period)

        return where(
            p.reform_2022.in_effect,
            needs_test_eligible,
            gross_income_eligible & needs_test_eligible,
        )

    def formula_2015_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ny.otda.tanf

        # A family with recent assistance takes the percentage disregard in the
        # needs test. Any other family takes only the work expense disregard,
        # for each earner.
        gross_earned = spm_unit.members("ny_tanf_gross_earned_income", period)
        work_expense = p.income.earned_income_deduction.flat
        earned_after_work_expense = spm_unit.sum(max_(gross_earned - work_expense, 0))
        unearned_income = add(spm_unit, period, ["ny_tanf_gross_unearned_income"])
        income = where(
            spm_unit("ny_tanf_has_recent_assistance", period),
            spm_unit("ny_tanf_countable_income", period),
            earned_after_work_expense + unearned_income,
        )
        # Income equal to need fails the test. Income is taken to the cent,
        # as the budget runs in dollars and cents, which also keeps float32
        # noise from passing income that equals need.
        need = spm_unit("ny_tanf_budgeted_need", period)
        needs_test_eligible = np.round(income, 2) < need

        # Gross income test (only applies pre-October 2022)
        gross_income_eligible = spm_unit("ny_tanf_gross_income_eligible", period)

        return where(
            p.reform_2022.in_effect,
            needs_test_eligible,
            gross_income_eligible & needs_test_eligible,
        )
