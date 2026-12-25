from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    countable_income_with,
    lowest_in_unit,
    spouse_in_unit,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_standard_assistance import (
    one_person_standard,
)


class ma_eaedc_separate_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Person with a Massachusetts EAEDC assistance unit of their own"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An elderly or disabled person whose own one-person grant is part of "
        "the household's EAEDC. When nobody passes the income test, the person "
        "who comes closest."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(1), (A)(2)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-335",
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        applicant = person(
            "ma_eaedc_elderly_or_disabled_applicant", period
        ) & ~unit.any(person("ma_eaedc_caretaker_family_member", period))
        spouse = spouse_in_unit(person, period)
        couple = applicant & (spouse >= 0) & applicant[max_(spouse, 0)]
        nobody_else = np.zeros(person.count, dtype=bool)
        own_income = countable_income_with(person, period, parameters, nobody_else)
        # Only a spouse who does not apply deems income.
        deemed = where(couple, 0, person("ma_eaedc_deemed_spouse_income", period))
        standard = one_person_standard(unit, period, parameters)
        # Compare whole cents, as the grant does.
        balance = np.rint(standard * 100) - np.rint((own_income + deemed) * 100)
        passes = applicant & (balance >= 0)
        closest = lowest_in_unit(person, applicant, -balance / 100)
        return where(unit.any(passes), passes, closest)
