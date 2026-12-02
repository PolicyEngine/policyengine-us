from policyengine_us.model_api import *


class md_tca_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA budgeted gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.07.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2022_11(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        gross_earned = person("tanf_gross_earned_income", period)
        p = parameters(period).gov
        md_income = p.states.md.tca.income

        # A supplied monthly TANF amount is already budgeted.
        supplied_amount = person.simulation._get_recorded_input_array(
            "tanf_gross_earned_income", period
        )
        if supplied_amount is None:
            sources = p.hhs.tanf.cash.income.sources.earned
            annual_earned = add(person, year, sources)
            # TCA Manual 902.3 drops cents from the weekly amount before conversion.
            weekly_earned = np.trunc(annual_earned / WEEKS_IN_YEAR)
            gross_earned = weekly_earned * md_income.budget_weeks_per_month

        # COMAR 07.03.03.13 D(1) excludes the child's entire earned income.
        student_child = (
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
            & (person("age", year) < md_income.child_student_age_limit)
        )
        child = person("is_child", year) | student_child
        return spm_unit.sum(where(child, 0, gross_earned))
