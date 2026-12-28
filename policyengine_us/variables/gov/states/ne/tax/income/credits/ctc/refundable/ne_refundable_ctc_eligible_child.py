from policyengine_us.model_api import *


class ne_refundable_ctc_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska refundable Child Tax Credit eligible child"
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-7203",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-7202",
        "https://revenue.nebraska.gov/businesses/child-care-tax-credit-act",
    )
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.tax.income.credits.ctc.refundable
        age_eligible = person("age", period) <= p.age_threshold
        is_dependent = person("is_tax_unit_dependent", period)
        age_eligible_dependent = age_eligible & is_dependent
        # Section 77-7203(1) allows licensed care, approved license-exempt
        # care, or income at or below the poverty guideline. A positive bill
        # after subsidy is one sign of care. When the subsidy pays in full,
        # 392 NAC 2-004(H) covers the first two provider types, so check
        # attendance for each child in the subsidized unit.
        paid_expenses = person.tax_unit("tax_unit_childcare_expenses", period) > 0
        qualifying_care = paid_expenses
        # The credit applies from tax year 2024 (77-7203(1)).
        if period.start.year >= 2024:
            subsidized = person.spm_unit("ne_child_care_subsidies", period) > 0
            attended = np.any(
                [
                    person("ne_child_care_subsidy_in_care", month)
                    for month in period.get_subperiods(MONTH)
                ],
                axis=0,
            )
            qualifying_care = paid_expenses | (subsidized & attended)
        income_eligible = person.tax_unit("ne_refundable_ctc_income_eligible", period)
        return age_eligible_dependent & (qualifying_care | income_eligible)
