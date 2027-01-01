from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class medicaid_listed_adult_must_file(Variable):
    value_type = bool
    entity = Person
    label = "Listed adult whose dependency claim fails and who must file for Medicaid"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s6012/#a-1",
        "https://uscode.house.gov/us/usc/t26/s6012/#f",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        # Nobody can claim this adult, so the threshold is a single filer's,
        # not a dependent's.
        irs = parameters(period).gov.irs
        standard = irs.deductions.standard
        exemption = irs.income.exemption
        age = person("age", period)
        aged = age >= standard.aged_or_blind.age_threshold
        threshold = (
            standard.amount.SINGLE
            + aged * standard.aged_or_blind.amount.SINGLE
            + (0 if exemption.suspended else exemption.amount)
        )
        gross_income = person("medicaid_irs_gross_income", period).astype(np.float64)
        # IRC 6012(f) requires income strictly above the threshold.
        excess = np.round(gross_income - threshold, 2)
        rule = irs.income.filing_requirement.standard_deduction_rule.applies
        must_file = where(rule, excess > 0, excess >= 0)
        return person("medicaid_listed_claim_fails", period) & must_file
