from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class medicaid_listed_adult_files_alone(Variable):
    value_type = bool
    entity = Person
    label = "Listed as a dependent, but alone on a return of their own for Medicaid"
    definition_period = YEAR
    documentation = (
        "A listed adult whose claim fails and whose own gross income requires a "
        "return is a filer who claims nobody, so their Medicaid household is "
        "that adult alone. Below the filing threshold the non-filer rules "
        "apply, which count their children at home."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(1)",
        "https://uscode.house.gov/us/usc/t26/s6012/#a-1",
    )

    def formula(person, period, parameters):
        # As in medicaid_listed_claim_fails.
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        # Nobody can claim this adult, so the threshold is a single filer's,
        # not a dependent's.
        irs = parameters(period).gov.irs
        standard = irs.deductions.standard
        exemption = irs.income.exemption
        aged = person("age", period) >= standard.aged_or_blind.age_threshold
        threshold = (
            standard.amount.SINGLE
            + aged * standard.aged_or_blind.amount.SINGLE
            + (0 if exemption.suspended else exemption.amount)
        )
        gross_income = person("medicaid_irs_gross_income", period)
        must_file = np.round(gross_income - threshold, 2) >= 0
        return person("medicaid_listed_claim_fails", period) & must_file
