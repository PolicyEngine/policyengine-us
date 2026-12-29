from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_age import (
    age_in_tafi_month,
)
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_caretaker_status import (
    CaretakerStatus,
    MINOR_PARENT_AGE_GAP,
    has_tafi_caretaker,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_income_limit_comparison import (
    annual_cents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.household.demographic.person.divorce_year import (
    divorce_year,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def _age_eligible_dependent_child(person, period, age):
    year = period.this_year
    if str(period.start) >= "2019-04-11":
        # IDAPA 16.03.08.010.07 (4-11-19; renumbered .06 on 3-17-22): under 18.
        return age < 18
    # Historical IDAPA 16.03.08.010.07 (3-30-01 through 4-10-19): under 18,
    # or under 19 (including fractional ages 18.x) attending secondary school
    # full time. is_in_k12_nonpublic_school explicitly denotes full-time K-12.
    return (age < 18) | (
        (age < 19)
        & person("is_in_secondary_school", year)
        & (
            person("is_full_time_student", year)
            | person("is_in_k12_nonpublic_school", year)
        )
    )


class id_tafi_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable earned income"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 010.06/.07, 125, 126.02, 127, 128, 215.03 (7-1-98), 252 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=16",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=17",
        "https://adminrules.idaho.gov/rules/2018%20Archive/16/160308.pdf#page=6",
    )
    defined_for = StateCode.ID

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractional cents from uprating until the payment is floored.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        person = spm_unit.members
        year = period.this_year
        ages = age_in_tafi_month(person, period)
        age_eligible_child = _age_eligible_dependent_child(person, period, ages)
        attends_school = (
            person("is_in_k12_school", year)
            | person("is_in_k12_nonpublic_school", year)
            | person("is_in_secondary_school", year)
            | person("is_full_time_student", year)
            | person("is_full_time_college_student", year)
            | person("is_part_time_college_student", year)
            | person("four_year_college_student", year)
            | person("technical_institution_student", year)
        )
        # IDAPA 16.03.08.127: marriage removes dependent-child status permanently,
        # and subsequent separation, divorce, or widowhood does not restore it.
        filing_status = person.tax_unit("filing_status", year)
        files_married_or_surviving = (
            person("is_tax_unit_head_or_spouse", year)
            | (person.tax_unit.nb_persons() == 1)
        ) & (
            (filing_status == FilingStatus.SEPARATE)
            | (filing_status == FilingStatus.JOINT)
            | (filing_status == FilingStatus.SURVIVING_SPOUSE)
        )
        entered_divorce_year = person("divorce_year", year)
        is_divorced = (entered_divorce_year != divorce_year.default_value) & (
            entered_divorce_year <= period.start.year
        )
        is_ever_married = (
            (person.marital_unit.nb_persons() >= 2)
            | person("id_tafi_child_has_married", period)
            | person("is_tax_unit_spouse", year)
            | person("dependent_lives_with_spouse", year)
            | files_married_or_surviving
            | person("is_separated", year)
            | person("is_separated_under_decree", year)
            | person("is_surviving_spouse", year)
            | person("is_surviving_spouse_of_disabled_veteran", year)
            | is_divorced
        )
        is_potential_dependent = age_eligible_child & ~is_ever_married
        # Without explicit families, one family can span multiple homes.
        # A caretaker inferred from family ages must live with the student.
        first, second = co_resident_parent_indices(person, year)
        oldest_at_home = person.household.max(ages)
        resident = (
            (oldest_at_home >= 18)
            | (oldest_at_home - ages >= MINOR_PARENT_AGE_GAP)
            | (first >= 0)
            | (second >= 0)
            | (person("id_tafi_caretaker_status", period) == CaretakerStatus.PRESENT)
        )
        # The dependent child age parameter only starts in July 2021.
        exempt = (
            is_potential_dependent
            & attends_school
            & has_tafi_caretaker(person, period, ages, 18)
            & resident
            & ~person("is_household_head", year)
        )

        monthly = person("tanf_gross_earned_income", period).astype(np.float64)
        cents = np.zeros(person.count)
        for source in parameters(period).gov.hhs.tanf.cash.income.sources.earned:
            amount = person(source, year)
            # Only entered annual amounts are denominated in whole cents.
            if has_input_for_period(person.simulation, source, year):
                cents = cents + annual_cents(amount)[0]
            else:
                cents = cents + amount.astype(np.float64) * 100
        # 100 cents times 12 months. Keep the annual cents unless a monthly
        # override or reform changes the total by at least half a cent.
        same = np.abs(cents / 1_200 - monthly) < 0.005
        cents = where(same, cents, np.rint(monthly * 1_200))
        counted = person("id_tafi_family_member", period) & ~exempt
        return (
            spm_unit.sum(where(counted, cents, 0))
            * p.income.earned.countable_rate
            / 1_200
        )
