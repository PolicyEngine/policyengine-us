from policyengine_us.model_api import *


def positive_cents(amount):
    # Round each annual source before even one person's wages and
    # business income are combined at the inclusive burden threshold.
    return np.rint(max_(amount, 0).astype(np.float64) * 100)


class sc_liheap_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "South Carolina LIHEAP annual countable income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        # PDF pages 5-6
        "https://oeo.sc.gov/managedsites/prd/oeo/documents/2026%20LIHEAP%20State%20Plan.pdf#page=5",
        "https://oeo.sc.gov/managedsites/prd/oeo/documents/2026%20South%20Carolina%20LIHEAP%20Model%20Plan%20w%20Attachments.pdf#page=529",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.oeo.liheap.income
        person = spm_unit.members
        # Existing net business inputs approximate self-employment receipts
        # without a second expense deduction. Annual flows approximate 30 days.
        earned = 0
        for source in p.earned_sources:
            earned = earned + positive_cents(person(source, period))
        unearned = 0
        for source in p.unearned_sources:
            unearned = unearned + positive_cents(add(person, period, [source]))
        # OEO's 2024 guide calculates no income under age 18 apart from Social Security
        # or disability income. Legal settlements and earmarked receipts lack inputs.
        minor_income = 0
        for source in p.minor_unearned_sources:
            minor_income = minor_income + positive_cents(add(person, period, [source]))
        adult = person("age", period) >= p.adult_min_age
        cents = where(adult, earned + unearned, minor_income)
        # State-placed foster children are not household members.
        foster = person("is_in_foster_care", period.first_month)
        return spm_unit.sum(where(foster, 0, cents)) / 100
